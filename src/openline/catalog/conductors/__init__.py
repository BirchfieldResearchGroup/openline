"""Catalog conductors."""

from . import astm, bs, csa, iec

__all__ = ["astm", "bs", "csa", "iec"]


tables = (
    astm.a460_30ehs.group,
    astm.a460_30hs.group,
    astm.a460_40hs.group,
    astm.a475_ehs.group,
    astm.a475_hs.group,
    astm.b231.group,
    astm.b232.group,
    astm.b399.group,
    astm.b416.group,
    astm.b524.group,
    astm.b549.group,
    astm.b778.group,
    astm.b779.group,
    astm.b779_aw.group,
    astm.b856.group,
    astm.b856_aw.group,
    astm.b857.group,
    astm.b857_aw.group,
    bs.bs_en50182_al3.group,
    csa.c49.group,
    csa.c61089.group,
    csa.c61089_a1.group,
    iec.a1.group,
    iec.a1_a2.group,
    iec.a1_a3.group,
    iec.a1_syz.group,
    iec.a2.group,
    iec.a2_syz.group,
    iec.a3.group,
    iec.a3_syz.group,
)
