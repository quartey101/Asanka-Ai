import pytest

from app.services.dialog import Turn, step


def play(menu, *texts):
    result = Turn("taking", {}, "", "")
    for text in texts:
        result = step(result.state, result.data, text, menu.index())
    return result


def test_conversation(menu):
    r = play(
        menu,
        "two plates of jollof rice",
        "chicken for both. add two Cokes",
        "actually change one Coke to a Sprite",
        "done",
    )
    assert r.state == "confirmation"
    assert "2 Jollof Rice with Chicken, 1 Coke, 1 Sprite" in r.prompt
    assert step(r.state, r.data, "yes", menu.index()).state == "completion"
    assert (
        play(
            menu,
            "I want two plates of jollof rice, one with chicken and the other with fish. Add two Cokes.",
            "done",
        ).data["quote"]["total"]
        == 3465
    )


def test_correction(menu):
    r = play(
        menu, "coke", "done", "no", "change coke to three", "remove one coke", "done"
    )
    assert r.data["quote"]["total"] == 420
    assert play(menu, "coke", "done", "add sprite", "yes").state != "completion"
    assert play(menu, "jollof", "fish", "modify jollof with chicken", "done").data[
        "cart"
    ][0]["modifiers"] == ["CH"]


@pytest.mark.parametrize(
    "utterance,action",
    [
        ("yes", "clarify"),
        ("do you have sprite", "availability"),
        ("how much is coke", "price"),
        ("me pɛ jollof rice with chicken", "add"),
        ("quiero dos cokes", "add"),
        ("je voudrais deux cokes", "add"),
        ("cancel", "cancel"),
        ("allergy", "handoff"),
        ("coke and lobster", "clarify"),
        ("no coke", "clarify"),
    ],
)
def test_intents(menu, utterance, action):
    assert play(menu, utterance).intent == action


def test_unclear(menu):
    assert play(menu, "", "", "").state == "handoff"
    assert play(menu, "jollof", "done", "yes").state != "completion"


def test_repeated_additions_stay_editable(menu):
    r = play(menu, "coke", "add coke", "remove one coke", "done")
    assert r.data["quote"]["total"] == 210
    r = play(menu, "coke", "sprite", "replace sprite with coke", "change coke to three")
    assert r.data["cart"] == [{"item_id": "C", "quantity": 3, "modifiers": []}]


def test_multiple_modifiers_and_another_dish(menu):
    r = play(menu, "jollof with chicken and extra spicy and a coke", "done")
    assert r.state == "confirmation"
    assert r.data["cart"][0]["modifiers"] == ["CH", "SP"]
    assert r.data["cart"][1]["item_id"] == "C"
    assert play(menu, "jollof with fish and chicken").intent == "clarify"


def test_different_modifiers_remain_distinct(menu):
    r = play(menu, "jollof with chicken", "jollof with fish", "remove one jollof")
    assert r.intent == "clarify"
    assert len(r.data["cart"]) == 2


def test_ambiguous_side_or_option_needs_clarification(menu):
    menu.index()["S"].aliases.append("extra spicy")
    r = play(menu, "coke", "jollof with chicken and extra spicy")
    assert r.intent == "clarify"
    assert [p["item_id"] for p in r.data["cart"]] == ["C"]


def test_empty_menu_hands_off(menu):
    for dish in menu.items:
        dish.available = False
    assert play(menu, "menu").state == "handoff"
