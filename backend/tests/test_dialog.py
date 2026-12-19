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
