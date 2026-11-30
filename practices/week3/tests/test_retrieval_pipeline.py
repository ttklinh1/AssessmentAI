from app.chunking import chunk_text


def test_short_document_produces_one_chunk_and_preserves_source():
    text = '# Header\nFirst line.\nSecond line.'
    chunks = chunk_text(text, chunk_size=650, overlap=100)
    assert len(chunks) == 1
    assert chunks[0].text == text
    assert chunks[0].start_line == 1
    assert chunks[0].end_line == 3
    assert chunks[0].start_char == 0


def test_long_document_chunks_overlap():
    text = ' '.join(f'token{i}' for i in range(1200))
    chunks = chunk_text(text, chunk_size=500, overlap=100)
    assert len(chunks) == 3
    assert chunks[0].text.split()[-100:] == chunks[1].text.split()[:100]
    assert chunks[1].text.split()[-100:] == chunks[2].text.split()[:100]


def test_invalid_chunk_configuration_rejected():
    try:
        chunk_text('hello', chunk_size=10, overlap=10)
    except ValueError:
        pass
    else:
        raise AssertionError('Expected ValueError')


def test_training_manifest_has_15_existing_documents_and_20_gold_queries():
    import json
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    manifest = json.loads((root / 'data/documents/manifest.json').read_text(encoding='utf-8'))
    gold = json.loads((root / 'data/evaluation/retrieval_gold.json').read_text(encoding='utf-8'))
    assert len(manifest) == 15
    assert all((root / item['path']).is_file() for item in manifest)
    assert len(gold) == 20


def test_training_manifest_has_15_existing_documents_and_20_gold_queries():
    import json
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    manifest = json.loads((root / 'data/documents/manifest.json').read_text(encoding='utf-8'))
    gold = json.loads((root / 'data/evaluation/retrieval_gold.json').read_text(encoding='utf-8'))
    assert len(manifest) == 15
    assert all((root / item['path']).is_file() for item in manifest)
    assert len(gold) == 20
