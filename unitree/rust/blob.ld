ENTRY(hand)
SECTIONS {
  . = 0;
  .all : SUBALIGN(1) { *(.text.hand) *(.text.zdata) }
  /* `hand` has no panicking path, so its handler can go. Anything else left
     over would be a missing piece of the blob. */
  /DISCARD/ : { *(.unreachable) *(.comment) *(.note*) *(.debug*) *(.eh_frame*) }
  .leftover : { *(*) }
  ASSERT(SIZEOF(.leftover) == 0, "policy.rs emitted a section the blob does not carry")
}
