from table import render_records, render_table


def _raises(**kwargs):
    try:
        render_table(["a", "b"], [[1, 2]], **kwargs)
    except ValueError:
        return
    raise AssertionError(f"{kwargs} should raise ValueError")


def test_default_output_unchanged():
    out = render_table(["Name", "Ok"], [["x", True], [None, False]])
    assert out == "\n".join([
        "| Name | Ok  |",
        "| ---- | --- |",
        "| x    | yes |",
        "|      | no  |",
    ])


def test_center_odd_and_even_padding():
    out = render_table(["Title"], [["ab"], ["abcd"], ["a"]], align=["center"])
    assert out.split("\n") == [
        "| Title |",
        "| :---: |",
        "|  ab   |",
        "| abcd  |",
        "|   a   |",
    ]


def test_center_minimum_width_separator():
    out = render_table(["x"], [["y"]], align=["center"])
    assert out.split("\n") == ["|  x  |", "| :-: |", "|  y  |"]


def test_none_entries_mean_default():
    out = render_table(["a", "b", "c"], [[1, 2, 3]], align=[None, "right", None])
    assert out.split("\n") == [
        "| a   |   b | c   |",
        "| --- | --: | --- |",
        "| 1   |   2 | 3   |",
    ]


def test_explicit_left_separator():
    out = render_table(["long header"], [["v"]], align=["left"])
    assert out.split("\n")[1] == "| :---------- |"
    assert out.split("\n")[2] == "| v           |"


def test_align_validation():
    _raises(align=["left"])
    _raises(align=["left", "right", "center"])
    _raises(align=["left", "middle"])
    _raises(align=["LEFT", None])


def test_pipe_escaping_affects_width():
    out = render_table(["a|b", "c"], [["x|y|z", "ok"]])
    assert out.split("\n") == [
        "| a\\|b    | c   |",
        "| ------- | --- |",
        "| x\\|y\\|z | ok  |",
    ]


def test_pipe_escaping_with_alignment():
    out = render_table(["k"], [["|"]], align=["right"])
    assert out.split("\n") == ["|   k |", "| --: |", "|  \\| |"]


def test_row_length_still_checked():
    try:
        render_table(["a", "b"], [[1]], align=["left", "left"])
    except ValueError:
        pass
    else:
        raise AssertionError("short row should raise")


def test_render_records_escapes():
    out = render_records([{"cmd": "a | b"}])
    assert out.split("\n") == ["| cmd    |", "| ------ |", "| a \\| b |"]
