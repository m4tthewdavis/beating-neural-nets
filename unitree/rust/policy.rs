//! The 365-byte pen-spinning policy as freestanding Rust. `build.sh` turns it
//! into `hand.bin`, a flat x86-64 function with no runtime, libc or relocations.
#![cfg_attr(blob, no_std, no_main)]

use core::arch::asm;

/// Everything the policy knows, packed so that one pointer reaches all of it.
#[repr(C, packed)]
struct Data {
    /// Radians per unit of `poses`.
    scale: f64,
    /// Heading gain, height gain and offset of the starting phase, in ticks.
    phase: [f32; 3],
    /// 22 joints by 8 poses, the decoded `(ord(c) + 26) % 226 - 127`.
    poses: [u8; 176],
}

#[cfg_attr(blob, unsafe(link_section = ".text.zdata"))]
static DATA: Data = Data {
    scale: 0.014,
    // Python uses 18.299. Two turns of the loop (96) keep the phase positive,
    // and -0.5 turns the FPU's round-to-nearest into a floor.
    phase: [-15.278875, -139.94, 18.299 + 96.0 - 0.5],
    poses: *include_bytes!("table.bin"),
};

/// Write the 22 joint targets (radians) for one 20 ms tick.
///
/// Python takes the pen's heading from `((x + iy) ** 1e-6).imag * -15278875`,
/// which is `-15.278875 * atan2(y, x)` to about one part in 100,000. The x87
/// unit has atan2 in one instruction.
///
/// # Safety
/// `eye` must point to 6 readable f64s and `out` to 22 writable ones.
#[cfg_attr(blob, unsafe(no_mangle), unsafe(link_section = ".text.hand"))]
pub unsafe extern "C" fn hand(eye: *const f64, tick: u32, out: *mut f64) {
    unsafe {
        let mut data = &raw const DATA as *const u8;
        // `out` doubles as scratch space for the integer phase. Handing `data`
        // back out of the block stops LLVM from computing its address twice.
        asm!(
            "fld qword ptr [{e} + 32]",
            "fld qword ptr [{e} + 24]",
            "fpatan",
            "fmul dword ptr [{d} + 8]",
            "fld qword ptr [{e} + 16]",
            "fmul dword ptr [{d} + 12]",
            "faddp",
            "fadd dword ptr [{d} + 16]",
            "fistp dword ptr [{o}]",
            e = in(reg) eye, d = inout(reg) data, o = in(reg) out,
            out("st(0)") _, out("st(1)") _, out("st(2)") _, out("st(3)") _,
            out("st(4)") _, out("st(5)") _, out("st(6)") _, out("st(7)") _,
            options(nostack),
        );
        let scale = *(data as *const f64);
        // Each pose lasts six ticks; eight poses make the loop.
        let pose = (*(out as *const u32) + tick) / 6 % 8;
        let mut angle = data.add(20 + pose as usize) as *const i8;
        let mut out = out;
        let mut left = 22;
        loop {
            *out = *angle as f64 * scale;
            out = out.add(1);
            angle = angle.add(8);
            left -= 1;
            if left == 0 {
                break;
            }
        }
    }
}

#[cfg(blob)]
#[panic_handler]
#[unsafe(link_section = ".unreachable")]
fn panic(_: &core::panic::PanicInfo) -> ! {
    loop {}
}
