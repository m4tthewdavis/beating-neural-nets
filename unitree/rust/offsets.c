// Prints the few MuJoCo struct offsets sim.rs needs, from the installed headers.
#include <mujoco/mujoco.h>
#include <stddef.h>
#include <stdio.h>
#define AT(name, type, field) \
  printf("pub const %s: usize = %zu;\n", #name, offsetof(type, field))
#define SIZE(name, value) printf("pub const %s: usize = %zu;\n", #name, (size_t)(value))
int main(void) {
  printf("pub const VERSION: i32 = %d;\n", mjVERSION_HEADER);
  AT(M_NQ, mjModel, nq);
  AT(M_NBODY, mjModel, nbody);
  AT(M_NGEOM, mjModel, ngeom);
  AT(M_GEOM_BODYID, mjModel, geom_bodyid);
  AT(M_GEOM_SIZE, mjModel, geom_size);
  AT(M_FRICTIONLOSS, mjModel, dof_frictionloss);
  AT(D_QPOS, mjData, qpos);
  AT(D_QVEL, mjData, qvel);
  AT(D_CTRL, mjData, ctrl);
  AT(D_WARNING, mjData, warning);
  AT(D_NCON, mjData, ncon);
  AT(D_CONTACT, mjData, contact);
  AT(C_DIST, mjContact, dist);
  AT(C_GEOM, mjContact, geom);
  AT(W_NUMBER, mjWarningStat, number);
  SIZE(C_SIZE, sizeof(mjContact));
  SIZE(W_SIZE, sizeof(mjWarningStat));
  SIZE(N_WARNING, mjNWARNING);
  SIZE(NQ_BYTES, sizeof(((mjModel*)0)->nq));
  return 0;
}
