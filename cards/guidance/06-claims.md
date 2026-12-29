Do not think in comments; write the code at once. Use this pattern for each line:
NUM = r'(?<![\w.,])(\d+(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)'
CLAIM = re.compile(NUM + r'(?:(x)(?!\w)|(\s+times\s+faster)|(\s?%))', re.IGNORECASE)
group 1 is the number (remove the commas, then float), group 4 is set for percent, otherwise it is a factor. The look-behind already keeps out 0x10, v2.0 and 1920x1080.
Whole words: re.search(r'\b(?:up to|may|can|could|potentially)\b', line, re.I).
