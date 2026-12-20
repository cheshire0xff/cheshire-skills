"""Whether the image tool got the prompt that was sent."""

from image_making.prompt_check import UNCHANGED, Used, differences, report

SENT = "A lighthouse at sunset.\nWide, about 16:9.\nNo text."


def test_the_same_prompt_is_unchanged() -> None:
    assert report(SENT, Used([SENT])) == UNCHANGED


def test_line_endings_and_space_around_the_prompt_dont_count() -> None:
    assert differences(SENT, "\n" + SENT.replace("\n", "\r\n") + "\n\n") == []


def test_a_difference_is_a_warning_that_shows_it_line_by_line() -> None:
    used = SENT.replace("16:9", "3:2") + "\n</prompt>"
    lines = report(SENT, Used([used])).splitlines()
    assert lines[0].startswith("Warning: the image tool got a different prompt than the one")
    assert lines[1:3] == ["--- sent", "+++ image tool"]
    assert "-Wide, about 16:9." in lines
    assert "+Wide, about 3:2." in lines
    assert "+</prompt>" in lines
    assert " A lighthouse at sunset." in lines  # context


def test_each_call_with_another_prompt_gets_its_own_warning() -> None:
    lines = report(SENT, Used([SENT, "Something else."])).splitlines()
    assert lines[0] == ("Warning: the image tool got a different prompt in call 2 of 2 than "
                        "the one sent. How it differs:")
    assert sum(line.startswith("Warning:") for line in lines) == 1


def test_a_prompt_that_cant_be_found_is_a_warning_with_the_reason() -> None:
    assert report(SENT, Used([], "found no log")) == (
        "Warning: the prompt couldn't be checked: found no log")
