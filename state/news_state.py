# Holds the currently processed newspaper page in memory

CURRENT_PAGE = {
    "processed": False,     # Has Gemini structured it?
    "articles": [],         # List of articles
    "last_read_index": None # Which article was last read
}

def reset_page():
    CURRENT_PAGE["processed"] = False
    CURRENT_PAGE["articles"] = []
    CURRENT_PAGE["last_read_index"] = None
