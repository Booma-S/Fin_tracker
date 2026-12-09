def safe_csv_cell(value):
    """Stop spreadsheet formula injection when users open exported CSVs in Excel."""
    text = str(value)
    return "'" + text if text[:1] in ("=", "+", "-", "@", "\t", "\r") else text
