from documind.chunking import Chunk
from documind.evidence import qualify, split_question
from documind.generation import answer_parts, answer_question
from documind.index import Hit


def hit(name, text, rank=1):
    return Hit(Chunk(name, name, f"{name}.txt", 0, text, line_start=1, line_end=1), 0.7, rank)


def forbidden(_messages):
    raise AssertionError("The model must not run without qualifying evidence.")


def test_no_generation_when_source_mentions_topic_without_value():
    result = answer_question(
        "What is the late return fee for the library projector?",
        [hit("library", "Return the library projector within five days. Late returns go to the librarian.")],
        forbidden,
    )
    assert result["status"] == "insufficient_evidence"
    assert result["citations"] == []


def test_exact_quote_with_wrong_fact_is_rejected():
    result = answer_question(
        "How many days can staff keep the loan laptop?",
        [hit("policy", "Staff can keep the loan laptop for seven days.")],
        lambda _: '{"source":1,"quote":"Staff can keep the loan laptop"}',
    )
    assert result["status"] == "insufficient_evidence"


def test_matching_scope_does_not_prove_requested_time():
    result = answer_question(
        "What time does the booking portal refresh?",
        [hit("schedule", "The booking portal accepts new reservations until 18:00.")],
        forbidden,
    )
    assert result["status"] == "insufficient_evidence"


def test_unresolved_conflicting_values_abstain():
    hits = [hit("onsite", "On-site staff receive a blue locker tag."),
            hit("remote", "Remote staff receive a green locker tag.", 2)]
    assert qualify("What color locker tag do staff receive?", hits) == []


def test_facets_require_distinct_grounded_sources():
    question = "Which colors are used for weekday and weekend museum visitor badges?"
    hits = [hit("weekday", "Weekday museum visitor badges are red."),
            hit("weekend", "Weekend museum visitor badges are blue.", 2)]
    plan = [(part, qualify(part, hits)) for part in split_question(question)]
    chat = iter(['{"source":1,"quote":"red"}', '{"source":1,"quote":"blue"}'])
    output = answer_parts(plan, lambda _: next(chat))
    assert output["answer"] == "red\nblue"
    assert [citation["filename"] for citation in output["citations"]] == ["weekday.txt", "weekend.txt"]
    assert answer_parts([(plan[0][0], []), plan[1]], forbidden)["citations"] == []


def test_duration_words_and_date_paraphrase_are_grounded():
    output = answer_question(
        "How many business days can an employee wait to return a key?",
        [hit("keys", "Employees must return the key within four business days.")],
        lambda _: '{"source":1,"quote":"four business days"}',
    )
    assert output["status"] == "answered"
    output = answer_question(
        "What is the cutoff date for registration for the safety workshop?",
        [hit("workshop", "Enrollment for the safety training closes on April 27.")],
        lambda _: '{"source":1,"quote":"April 27"}',
    )
    assert output["status"] == "answered"


def test_requested_party_requires_the_right_action():
    result = answer_question(
        "Which team approves replacement camera requests?",
        [hit("camera", "The Campus Imaging Team reviews replacement camera requests for completeness.")],
        forbidden,
    )
    assert result["status"] == "insufficient_evidence"


def test_generic_attribute_and_quantitative_unit_are_mandatory():
    result = answer_question(
        "What is the warranty policy for the portable card reader?",
        [hit("reader", "Collect the portable card reader at the reception desk.")],
        forbidden,
    )
    assert result["status"] == "insufficient_evidence"
    result = answer_question(
        "What is the file size limit for conference recordings?",
        [hit("recording", "The conference recording portal accepts up to 20 uploads.")],
        forbidden,
    )
    assert result["status"] == "insufficient_evidence"


def test_compound_fields_share_topic_and_fail_closed_over_cap():
    question = "What are the email address and phone number for the ceramics studio?"
    parts = split_question(question)
    assert parts == [
        "What are the email address for the ceramics studio?",
        "What are phone number for the ceramics studio?",
    ]
    hits = [
        hit("mail", "The ceramics studio email address is studio@example.org."),
        hit("phone", "The ceramics studio phone number is 555-123-7890.", 2),
    ]
    replies = iter(['{"source":1,"quote":"studio@example.org"}', '{"source":1,"quote":"555-123-7890"}'])
    result = answer_parts([(part, qualify(part, hits)) for part in parts], lambda _: next(replies))
    assert result["status"] == "answered"
    assert len(result["citations"]) == 2
    oversized = split_question("What is A? What is B? What is C? What is D? What is E?")
    assert not oversized
    assert answer_parts([], forbidden)["status"] == "insufficient_evidence"
