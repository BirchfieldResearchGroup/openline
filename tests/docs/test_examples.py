"""Each gallery script runs independently and produces displayable results."""

import runpy
from pathlib import Path

import matplotlib
import pytest

matplotlib.use("Agg")  # figures stay in memory; plt.show() opens no window

import matplotlib.pyplot as plt
from docutils import nodes

from openline_sphinx.directives import example_code, without_docstring

EXAMPLES = sorted((Path(__file__).parents[2] / "examples").rglob("*.py"))


@pytest.mark.filterwarnings("ignore:.*cannot be shown:UserWarning")
@pytest.mark.parametrize(
    "example", EXAMPLES, ids=[f"{path.parent.name}/{path.stem}" for path in EXAMPLES]
)
def test_example_runs(example: Path, capsys: pytest.CaptureFixture[str]) -> None:
    try:
        values = runpy.run_path(str(example), run_name="__main__")
        if example.stem == "patagotitan":
            assert len(values["study"].responses) == len(values["cases"]) == 17
            assert values["ground"].status == "pass"
            steel = values["steel_checks"]
            assert steel.status == "pass"
            assert not steel.missing
            assert not steel.failed
            assert {c.rule for c in steel.checks} >= {
                "Bolt interaction",
                "Grip fit",
                "Row rupture",
                "Tube development",
                "Weld group",
                "Tear-out",
                "Brace transfer",
            }
            service = values["service"]
            assert service.status == "pass"
            euler = [c for c in service.checks if c.rule == "Stay buckling"]
            assert len(euler) == 17 * 12
            assert max(c.utilization for c in euler) == pytest.approx(0.67765, rel=0.003)
            assert all(
                sum(len(s.stays) for s in r.supports) == 12 for r in values["study"].responses
            )
        code = without_docstring(example.read_text(encoding="utf-8"))
        blocks = example_code(code, values)
        results = [
            block for block in blocks if isinstance(block, (nodes.table, nodes.definition_list))
        ]
        assert results
        assert all("# Results:" not in block.astext() for block in blocks)
        for result in results:
            if isinstance(result, nodes.table):
                body = next(result.findall(nodes.tbody))
                assert list(body.findall(nodes.row))
            else:
                assert list(result.findall(nodes.definition))
    finally:
        plt.close("all")
    assert capsys.readouterr().out == ""
