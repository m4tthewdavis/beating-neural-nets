//! Pen-spinning evaluator in Rust: the same drops, physics engine and scoring as
//! `../eval.py`, without Python in the loop. `compare.py` builds the inputs.
//!
//!     sim scene.mjb drops.bin [--threads N] [--fast] [--tempo X] [--full] [--dump FILE]
//!     sim --bench

use std::ffi::{CString, c_char, c_int, c_void};
use std::io::Write;
use std::sync::Mutex;
use std::sync::atomic::{AtomicUsize, Ordering};
use std::time::Instant;

mod fast;
mod policy;
#[allow(dead_code)]
mod offsets {
    include!(concat!(env!("OUT_DIR"), "/offsets.rs"));
}
use offsets::*;

const JOINTS: usize = 22;
const NQ: usize = JOINTS + 7;
const TICKS: usize = 60 * 50;
const SUBSTEPS: usize = 4;
/// Ticks before `--tempo` applies.
const CATCH: usize = 50;
/// Seed, starting qpos, camera reading.
const ROW: usize = 1 + NQ + 6;
const HEADER: usize = 3 * JOINTS + 1;

#[link(name = "mujoco")]
unsafe extern "C" {
    fn mj_version() -> c_int;
    fn mj_loadModel(path: *const c_char, vfs: *const c_void) -> *mut u8;
    fn mj_copyModel(dest: *mut u8, src: *const u8) -> *mut u8;
    fn mj_makeData(m: *const u8) -> *mut u8;
    fn mj_resetData(m: *const u8, d: *mut u8);
    fn mj_forward(m: *const u8, d: *mut u8);
    fn mj_step(m: *const u8, d: *mut u8);
    fn mj_deleteData(d: *mut u8);
    fn mj_deleteModel(m: *mut u8);
}

/// Read a struct field at a byte offset.
unsafe fn field<T: Copy>(base: *const u8, offset: usize) -> T {
    unsafe { (base.add(offset) as *const T).read() }
}

/// Joint friction falls from `dynamic + diff` to `dynamic` as a joint speeds up.
struct Friction<'a> {
    dynamic: &'a [f64],
    diff: &'a [f64],
    fixed: &'a [f64],
    speed: f64,
}

#[derive(Clone, Copy, Default)]
struct Outcome {
    pass: bool,
    turns: f64,
    steps: usize,
}

struct Options {
    hand: unsafe extern "C" fn(*const f64, u32, *mut f64),
    tempo: f64,
    full: bool,
}

/// One thread's copy of the scene.
struct World {
    m: *mut u8,
    d: *mut u8,
    pen: usize,
    radius: f64,
    half: f64,
    qpos: *mut f64,
    qvel: *const f64,
    ctrl: *mut f64,
    friction: *mut f64,
    body: *const c_int,
}

impl World {
    unsafe fn new(source: *const u8) -> Self {
        unsafe {
            let m = mj_copyModel(std::ptr::null_mut(), source);
            let d = mj_makeData(m);
            let body: *const c_int = field(m, M_GEOM_BODYID);
            let last = field::<i64>(m, M_NBODY) as c_int - 1;
            let pen = (0..field::<i64>(m, M_NGEOM) as usize)
                .find(|&g| *body.add(g) == last)
                .expect("the pen is the last body");
            let size: *const f64 = field(m, M_GEOM_SIZE);
            World {
                m,
                d,
                pen,
                radius: *size.add(3 * pen),
                half: *size.add(3 * pen + 1),
                qpos: field(d, D_QPOS),
                qvel: field(d, D_QVEL),
                ctrl: field(d, D_CTRL),
                friction: field(m, M_FRICTIONLOSS),
                body,
            }
        }
    }

    unsafe fn touching(&self) -> bool {
        unsafe {
            let contacts: *const u8 = field(self.d, D_CONTACT);
            (0..field::<c_int>(self.d, D_NCON) as usize).any(|i| {
                let c = contacts.add(i * C_SIZE);
                let [a, b]: [c_int; 2] = field(c, C_GEOM);
                (a as usize == self.pen || b as usize == self.pen)
                    && *self.body.add(a as usize) != 0
                    && *self.body.add(b as usize) != 0
                    && field::<f64>(c, C_DIST) <= 0.0
            })
        }
    }

    unsafe fn warned(&self) -> bool {
        (0..N_WARNING)
            .any(|i| unsafe { field::<c_int>(self.d, D_WARNING + i * W_SIZE + W_NUMBER) } != 0)
    }

    /// The pen's long axis, and the height of its lowest point.
    unsafe fn pen_axis(&self) -> ([f64; 2], f64) {
        unsafe {
            let q = self.qpos.add(JOINTS);
            let [w, x, y, z] = [3, 4, 5, 6].map(|i| *q.add(i));
            let up = 2.0 * (x * z - w * y);
            let drop = self.radius * (1.0 - up * up).max(0.0).sqrt() + self.half * up.abs();
            (
                [1.0 - 2.0 * (y * y + z * z), 2.0 * (x * y + w * z)],
                *q.add(2) - drop,
            )
        }
    }

    /// `trace` receives qpos at the start and after every tick.
    unsafe fn run(
        &mut self,
        row: &[f64],
        f: &Friction,
        options: &Options,
        mut trace: Option<&mut Vec<f64>>,
    ) -> Outcome {
        unsafe {
            let start = &row[1..1 + NQ];
            let eye = &row[1 + NQ..];
            self.friction
                .copy_from_nonoverlapping(f.fixed.as_ptr(), JOINTS);
            mj_resetData(self.m, self.d);
            self.qpos.copy_from_nonoverlapping(start.as_ptr(), NQ);
            mj_forward(self.m, self.d);

            let mut out = Outcome::default();
            let (mut touched, mut fell, mut area) = (false, false, 0.0);
            let (mut last, _) = self.pen_axis();
            let mut target = [0.0; JOINTS];
            let mut save = |w: &World| {
                if let Some(t) = trace.as_deref_mut() {
                    t.extend_from_slice(std::slice::from_raw_parts(w.qpos, NQ));
                }
            };
            save(self);
            'motion: for tick in 0..TICKS {
                // Catch at the normal speed, then change tempo.
                let settled = tick.saturating_sub(CATCH);
                let beat = (tick - settled) as u32 + (settled as f64 * options.tempo) as u32;
                (options.hand)(eye.as_ptr(), beat, target.as_mut_ptr());
                for (j, angle) in target.iter().enumerate() {
                    *self.ctrl.add(2 * j) = *angle;
                }
                for _ in 0..SUBSTEPS {
                    for j in 0..JOINTS {
                        let v = *self.qvel.add(j) / f.speed;
                        *self.friction.add(j) = f.dynamic[j] + f.diff[j] * (-(v * v)).exp();
                    }
                    mj_step(self.m, self.d);
                    out.steps += 1;
                    if self.warned() {
                        return Outcome {
                            steps: out.steps,
                            ..Default::default()
                        };
                    }
                    touched = touched || self.touching();
                    let (axis, bottom) = self.pen_axis();
                    // The verdict is final once the pen lands.
                    fell |= bottom <= 0.0;
                    if fell && !options.full {
                        break 'motion;
                    }
                    if !fell {
                        area += last[0] * axis[1] - last[1] * axis[0];
                        last = axis;
                    }
                }
                save(self);
            }
            out.turns = area.abs() / std::f64::consts::TAU;
            out.pass = touched && !fell && out.turns >= 10.0;
            out
        }
    }
}

impl Drop for World {
    fn drop(&mut self) {
        unsafe {
            mj_deleteData(self.d);
            mj_deleteModel(self.m);
        }
    }
}

fn bench() {
    let mut eye = [-0.0035, 0.0162, 0.2441, 0.1669, -0.9418, -0.2918];
    let mut loop_ = [[0.0; JOINTS]; 48];
    let mut times = Vec::new();
    for _ in 0..21 {
        let n = 20_000;
        let t = Instant::now();
        for _ in 0..n {
            for (tick, out) in loop_.iter_mut().enumerate() {
                let e = std::hint::black_box(&mut eye);
                unsafe { policy::hand(e.as_ptr(), tick as u32, out.as_mut_ptr()) };
            }
            std::hint::black_box(&mut loop_);
        }
        times.push(t.elapsed().as_secs_f64() / n as f64);
    }
    times.sort_by(f64::total_cmp);
    println!("{:.1}", times[10] * 1e9);
}

fn main() {
    let mut files = Vec::new();
    let mut options = Options {
        hand: policy::hand,
        tempo: 1.0,
        full: false,
    };
    let mut threads = std::thread::available_parallelism().map_or(1, |n| n.get());
    let mut dump = None;
    let mut args = std::env::args().skip(1);
    while let Some(arg) = args.next() {
        let mut value = || args.next().expect("the option needs a value");
        match arg.as_str() {
            "--bench" => return bench(),
            "--fast" => options.hand = fast::hand,
            "--full" => options.full = true,
            "--threads" => threads = value().parse().expect("--threads takes a count"),
            "--tempo" => options.tempo = value().parse().expect("--tempo takes a number"),
            "--dump" => dump = Some(value()),
            _ => files.push(arg),
        }
    }
    let [scene, drops] = &files[..] else {
        panic!(
            "usage: sim scene.mjb drops.bin [--threads N] [--fast] [--tempo X] [--full] [--dump FILE]"
        )
    };
    assert_eq!(unsafe { mj_version() }, VERSION, "rebuild for this MuJoCo");

    let values: Vec<f64> = std::fs::read(drops)
        .expect("cannot read the drops")
        .chunks_exact(8)
        .map(|b| f64::from_le_bytes(b.try_into().unwrap()))
        .collect();
    let (header, rows) = values.split_at(HEADER);
    let rows: Vec<&[f64]> = rows.chunks_exact(ROW).collect();
    let friction = Friction {
        fixed: &header[..JOINTS],
        dynamic: &header[JOINTS..2 * JOINTS],
        diff: &header[2 * JOINTS..3 * JOINTS],
        speed: header[3 * JOINTS],
    };

    let path = CString::new(scene.as_str()).unwrap();
    let model = unsafe { mj_loadModel(path.as_ptr(), std::ptr::null()) };
    assert!(!model.is_null(), "cannot load {scene}");
    assert_eq!(unsafe { field::<i64>(model, M_NQ) } as usize, NQ);
    let shared = model as usize;

    let next = AtomicUsize::new(0);
    let results = Mutex::new(vec![(Outcome::default(), Vec::new()); rows.len()]);
    let clock = Instant::now();
    std::thread::scope(|scope| {
        for _ in 0..threads.clamp(1, rows.len().max(1)) {
            scope.spawn(|| unsafe {
                let mut world = World::new(shared as *const u8);
                loop {
                    let i = next.fetch_add(1, Ordering::Relaxed);
                    let Some(row) = rows.get(i) else { break };
                    let mut trace = Vec::new();
                    let keep = dump.is_some().then_some(&mut trace);
                    let outcome = world.run(row, &friction, &options, keep);
                    results.lock().unwrap()[i] = (outcome, trace);
                }
            });
        }
    });
    let seconds = clock.elapsed().as_secs_f64();
    unsafe { mj_deleteModel(model) };

    let results = results.into_inner().unwrap();
    for (row, (r, _)) in rows.iter().zip(&results) {
        let verdict = if r.pass { "PASS" } else { "FAIL" };
        println!("{}  {:6.2} effective turns  {verdict}", row[0], r.turns);
    }
    let wins = results.iter().filter(|(r, _)| r.pass).count();
    let steps: usize = results.iter().map(|(r, _)| r.steps).sum();
    println!(
        "Passed {wins}/{} ({:.1}%)",
        rows.len(),
        100.0 * wins as f64 / rows.len() as f64
    );
    eprintln!("{steps} steps in {seconds:.3} s on {threads} threads");
    if let Some(file) = dump {
        let mut f = std::io::BufWriter::new(std::fs::File::create(file).unwrap());
        for x in results.iter().flat_map(|(_, trace)| trace) {
            f.write_all(&x.to_le_bytes()).unwrap();
        }
    }
}
