import re

with open("pdf_text.txt", "r", encoding="utf-8") as f:
    text = f.read()

# Let's find the section for UG [4 Years Program(s)] using the placement header
def parse_section(text, sec_header):
    # Find the section start
    start_idx = text.find(sec_header)
    if start_idx == -1:
        # Try a relaxed search
        start_idx = text.find(sec_header.replace("Years", "Year"))
        if start_idx == -1:
            return None
            
    # Find the next section start or a page separator
    end_idx = len(text)
    for next_sec in ["UG [5", "PG [", "Ph.D", "Financial Resources", "--- PAGE"]:
        # Skip the current section header itself
        idx = text.find(next_sec, start_idx + 10)
        if idx != -1 and idx < end_idx:
            end_idx = idx
            
    sec_text = text[start_idx:end_idx]
    print(f"\n=== SECTION: {sec_header} ===")
    print(sec_text)
    
    # Let's search for the row containing "2023-24"
    lines = [line.strip() for line in sec_text.split("\n")]
    for idx, line in enumerate(lines):
        if "2023-24" in line:
            print("Found line containing 2023-24:", line)
            # Assemble subsequent lines to make sure we capture everything including the parentheses and numbers
            record_text = " ".join(lines[idx:idx+5])
            print("Assembled record text:", record_text)
            
            # Let's extract values
            # Pattern: 2023-24 followed by:
            # - graduated
            # - placed
            # - salary (digits)
            # - words (in parentheses)
            # - higher studies (digits after paren)
            # Let's do a robust regex
            match = re.search(r'2023-24\s+(\d+)\s+(\d+)\s+(\d+)\((.*?)\)\s*(\d+)', record_text)
            if match:
                grad, placed, salary, salary_words, higher = match.groups()
                print("PARSED REGEX:")
                print(f"  Graduated: {grad}")
                print(f"  Placed: {placed}")
                print(f"  Median Salary: {salary} ({salary_words})")
                print(f"  Higher Studies: {higher}")
                return grad, placed, salary, higher
            else:
                # Let's try split-based parser as a fallback
                # Find the numbers inside/outside parens
                # Let's find index of "2023-24"
                tokens = record_text.split()
                if "2023-24" in tokens:
                    yr_idx = tokens.index("2023-24")
                    if len(tokens) > yr_idx + 3:
                        grad = tokens[yr_idx+1]
                        placed = tokens[yr_idx+2]
                        # salary is the part before parenthesis
                        sal_part = tokens[yr_idx+3]
                        # Extract digits from salary
                        salary = "".join([c for c in sal_part.split("(")[0] if c.isdigit()])
                        # Find the higher studies count (it's the first number after the parenthesis block ends)
                        # Let's find the first token after the one containing the closing paren
                        higher = "0"
                        for t_idx in range(yr_idx + 3, len(tokens)):
                            if ")" in tokens[t_idx]:
                                # higher studies is the next token or the remainder of this token
                                if t_idx + 1 < len(tokens):
                                    higher = tokens[t_idx+1]
                                    # extract digits
                                    higher = "".join([c for c in higher if c.isdigit()])
                                break
                        print("PARSED TOKENS (FALLBACK):")
                        print(f"  Graduated: {grad}")
                        print(f"  Placed: {placed}")
                        print(f"  Median Salary: {salary}")
                        print(f"  Higher Studies: {higher}")
                        return grad, placed, salary, higher
    return None

parse_section(text, "UG [4 Years Program(s)]: Placement")
parse_section(text, "PG [2 Years Program(s)]: Placement")
