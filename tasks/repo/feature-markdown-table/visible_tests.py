from table import render_table


def test_left_and_right_alignment():
    out = render_table(["Item", "Qty"], [["apple", 3], ["kiwi", 12]], align=["left", "right"])
    assert out == "\n".join([
        "| Item  | Qty |",
        "| :---- | --: |",
        "| apple |   3 |",
        "| kiwi  |  12 |",
    ])
