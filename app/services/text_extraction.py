"""
Text extraction and preprocessing utilities.

Handles pulling raw text out of uploaded PDF / DOCX files and cleaning it
(tokenization, stop-word removal, punctuation removal, lemmatization) as
described in the project proposal's methodology section.
"""
import re
import string

from pypdf import PdfReader
from docx import Document as DocxDocument

import nltk
from nltk.corpus import stopwords
from nltk.stem import WordNetLemmatizer
from nltk.tokenize import word_tokenize

_lemmatizer = WordNetLemmatizer()
_stopwords = set(stopwords.words("english"))


def extract_text(filepath: str) -> str:
    """Extract raw text from a PDF or DOCX file on disk."""
    lower = filepath.lower()
    if lower.endswith(".pdf"):
        return _extract_pdf(filepath)
    elif lower.endswith(".docx"):
        return _extract_docx(filepath)
    raise ValueError(f"Unsupported file type: {filepath}")


def _extract_pdf(filepath: str) -> str:
    reader = PdfReader(filepath)
    chunks = []
    for page in reader.pages:
        text = page.extract_text() or ""
        chunks.append(text)
    return "\n".join(chunks)


def _extract_docx(filepath: str) -> str:
    doc = DocxDocument(filepath)
    paragraphs = [p.text for p in doc.paragraphs]
    # also pull text out of tables, since reports often have tabulated content
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                paragraphs.append(cell.text)
    return "\n".join(paragraphs)


def preprocess(text: str) -> str:
    """
    Clean text for similarity comparison:
    lowercase -> tokenize -> remove punctuation/stopwords -> lemmatize.
    """
    if not text:
        return ""

    text = text.lower()
    text = re.sub(r"\s+", " ", text)

    try:
        tokens = word_tokenize(text)
    except LookupError:
        tokens = text.split()

    cleaned = []
    for tok in tokens:
        if tok in string.punctuation:
            continue
        if tok in _stopwords:
            continue
        if not re.search(r"[a-zA-Z]", tok):
            continue
        cleaned.append(_lemmatizer.lemmatize(tok))

    return " ".join(cleaned)


def split_into_sections(text: str, max_words: int = 120):
    """
    Split a document into rough sections/paragraphs for section-level
    similarity highlighting, rather than only a single whole-document score.
    """
    paragraphs = [p.strip() for p in text.split("\n") if p.strip()]
    sections = []
    buffer_words = []
    for para in paragraphs:
        words = para.split()
        buffer_words.extend(words)
        if len(buffer_words) >= max_words:
            sections.append(" ".join(buffer_words))
            buffer_words = []
    if buffer_words:
        sections.append(" ".join(buffer_words))
    return sections
