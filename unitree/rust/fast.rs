//! An evolved grip that spins 1.5 times faster. Each joint is one 32-bit integer:
//! eight 4-bit poses, one after another. A pose lasts four ticks, so the clock,
//! in bits, is also how far to rotate the integer. `build.sh` makes `fast.bin`.
#![cfg_attr(blob, no_std, no_main)]

use core::arch::asm;

#[repr(C)]
struct Data {
    /// Heading and height gains of the starting phase, in ticks, then radians
    /// per unit of a rotated joint.
    gains: [f32; 3],
    joints: [u32; 22],
}

#[cfg_attr(blob, unsafe(link_section = ".text.zdata"))]
// SAFETY: every bit pattern is a valid Data.
static DATA: Data = unsafe { core::mem::transmute(*include_bytes!("fast-data.bin")) };

/// Write the 22 joint targets (radians) for one 20 ms tick.
///
/// # Safety
/// `eye` must point to 6 readable f64s and `out` to 22 writable ones.
#[cfg_attr(blob, unsafe(no_mangle), unsafe(link_section = ".text.hand"))]
pub unsafe extern "C" fn hand(eye: *const f64, tick: u32, out: *mut f64) {
    unsafe {
        let mut data = &raw const DATA as *const u8;
        // The starting phase, from the pen's heading (atan2) and height. `out`
        // doubles as scratch space.
        asm!(
            "fld qword ptr [{e} + 32]",
            "fld qword ptr [{e} + 24]",
            "fpatan",
            "fmul dword ptr [{d}]",
            "fld qword ptr [{e} + 16]",
            "fmul dword ptr [{d} + 4]",
            "faddp",
            "fistp dword ptr [{o}]",
            e = in(reg) eye, d = inout(reg) data, o = in(reg) out,
            out("st(0)") _, out("st(1)") _, out("st(2)") _, out("st(3)") _,
            out("st(4)") _, out("st(5)") _, out("st(6)") _, out("st(7)") _,
            options(nostack),
        );
        let pose = (*(out as *const u32)).wrapping_add(tick) & !3;
        let scale = *(data.add(8) as *const f32);
        let joints = data.add(12) as *const u32;
        let mut i = 0;
        loop {
            let angle = (*joints.add(i)).rotate_left(pose) as i32;
            *out.add(i) = (angle as f32 * scale) as f64;
            i += 1;
            if i == 22 {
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
