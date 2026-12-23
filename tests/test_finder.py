from auto_rag.retrieval import finder


def test_tokens_keep_codes_and_drop_stopwords():
    assert finder.tokens("What is the price of IT-001?") == ["price", "it-001"]
