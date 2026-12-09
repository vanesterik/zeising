from pathlib import Path

import pytest

from zeising.recipe import Logo
from zeising.server import fibonacci_rules, generate, refine


def _single(name: str, kind: str, size: int = 89) -> Logo:
    return Logo.model_validate(
        {"name": name, "base_shape": kind, "root": {"kind": kind, "size": size}}
    )


@pytest.fixture
def nine_logos() -> list[Logo]:
    return [
        _single(f"{kind}-{i}", kind, size)
        for kind, size in (("circle", 55), ("triangle", 89), ("square", 89))
        for i in range(3)
    ]


def test_generate_writes_files(tmp_path, nine_logos):
    result = generate("a calm roaster", nine_logos, str(tmp_path))
    assert result["errors"] == []
    assert len(list(tmp_path.glob("*.construction.svg"))) == 9
    assert len([p for p in tmp_path.glob("*.svg") if ".construction" not in p.name]) == 9
    assert (tmp_path / "index.html").is_file()
    assert all(Path(p).is_absolute() for p in [result["index_html"], *result["files"]])


def test_generate_requires_3_per_row(tmp_path, nine_logos):
    logos = nine_logos[:3] + [_single("extra", "circle", 55)] + nine_logos[3:6] + nine_logos[6:8]
    result = generate("x", logos, str(tmp_path))
    assert result["errors"]
    assert list(tmp_path.iterdir()) == []


def test_one_bad_logo_writes_nothing(tmp_path, nine_logos):
    nine_logos[0] = Logo.model_validate({"name": "ghost", "base_shape": "circle", "root": {
        "op": "difference", "children": [{"kind": "circle", "size": 8}, {"kind": "circle", "size": 13}]}})
    result = generate("x", nine_logos, str(tmp_path))
    assert any("ghost" in error for error in result["errors"])
    assert list(tmp_path.iterdir()) == []


def test_relative_output_dir_rejected(nine_logos):
    result = generate("x", nine_logos, "out")
    assert any("absolute" in error for error in result["errors"])


def test_tilde_expanded_and_dir_created(tmp_path, monkeypatch, nine_logos):
    monkeypatch.setenv("HOME", str(tmp_path))
    result = generate("x", nine_logos, "~/new/logos")
    assert result["errors"] == []
    assert (tmp_path / "new" / "logos" / "index.html").is_file()


def test_names_slugified_and_unique(tmp_path, nine_logos):
    nine_logos[0] = _single("../Sun Rise", "circle", 55)
    result = generate("x", nine_logos, str(tmp_path))
    assert result["errors"] == []
    assert (tmp_path / "sun-rise.svg").is_file()
    nine_logos[1] = _single("Sun  rise!", "circle", 55)
    clash = generate("x", nine_logos, str(tmp_path / "clash"))
    assert any("sun-rise" in error for error in clash["errors"])


def test_refine_centre_cell(tmp_path, nine_logos):
    chosen = _single("chosen", "circle", 34)
    result = refine(chosen, nine_logos[:8], str(tmp_path))
    assert result["errors"] == []
    html = (tmp_path / "index.html").read_text()
    names = [n.split("</div>")[0] for n in html.split('<div class="name">')[1:]]
    assert len(names) == 9 and names[4] == "chosen"


def test_rules_text_mentions_values():
    text = fibonacci_rules()
    assert "144" in text and "difference" in text
    example = text.split("```json")[1].split("```")[0]
    Logo.model_validate_json(example)


def test_non_latin_names_get_distinct_files(tmp_path, nine_logos):
    for i, name in enumerate("月星日火水木金土山"):
        nine_logos[i] = _single(name, nine_logos[i].base_shape, nine_logos[i].root.size)
    nine_logos[0] = _single("Café", "circle", 55)
    result = generate("x", nine_logos, str(tmp_path))
    assert result["errors"] == []
    assert (tmp_path / "cafe.svg").is_file()
    assert len(list(tmp_path.glob("*.construction.svg"))) == 9


def test_output_dir_that_is_a_file_returns_error(tmp_path, nine_logos):
    target = tmp_path / "taken"
    target.write_text("not a folder")
    result = generate("x", nine_logos, str(target))
    assert any(str(target) in error for error in result["errors"])


def test_write_failure_leaves_nothing(tmp_path, monkeypatch, nine_logos):
    real_write = Path.write_text
    calls = {"n": 0}

    def flaky(self, *args, **kwargs):
        calls["n"] += 1
        if calls["n"] == 5:
            raise OSError("disk full")
        return real_write(self, *args, **kwargs)

    monkeypatch.setattr(Path, "write_text", flaky)
    out = tmp_path / "logos"
    result = generate("x", nine_logos, str(out))
    assert any("disk full" in error for error in result["errors"])
    assert not out.exists() or list(out.iterdir()) == []
