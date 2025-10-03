import os
import hashlib

def dedup_txt_files_by_line2(directory: str):
    """
    Deduplicate .txt files in a directory by comparing content starting from line 2.
    Keeps only one copy of files with identical content (from line 2 onward).
    Deletes the duplicates.
    """
    seen = {}
    removed = []

    for fname in os.listdir(directory):
        if not fname.endswith(".txt"):
            continue

        path = os.path.join(directory, fname)
        with open(path, "r", encoding="utf-8") as f:
            lines = f.readlines()

        # Use everything from line 2 onward for comparison
        key_content = "".join(lines[1:]) if len(lines) > 1 else ""

        # Create a hash of the content for uniqueness
        content_hash = hashlib.md5(key_content.encode("utf-8")).hexdigest()

        if content_hash not in seen:
            seen[content_hash] = fname  # keep first occurrence
        else:
            # remove duplicate
            os.remove(path)
            removed.append(fname)

    print(f"✅ Dedup complete. Removed {len(removed)} duplicates: {removed}")
    return removed

dedup_txt_files_by_line2("data/clean")