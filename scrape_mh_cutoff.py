import fitz
import re
import sqlite3
import os
import sys

# Standard MHT-CET category codes for validation and clean-up
STANDARD_CATEGORIES = {
    'GOPENS', 'GSCS', 'GSTS', 'GVJS', 'GNT1S', 'GNT2S', 'GNT3S', 'GOBCS',
    'LOPENS', 'LSCS', 'LSTS', 'LVJS', 'LNT1S', 'LNT2S', 'LNT3S', 'LOBCS',
    'GOBCH', 'GSCH', 'GSTH', 'GVJH', 'GNT1H', 'GNT2H', 'GNT3H', 'GOBCO',
    'LOBCH', 'LSCH', 'LSTH', 'LVJH', 'LNT1H', 'LNT2H', 'LNT3H', 'LOBCO',
    'GOPENH', 'LOPENH', 'GOPENO', 'LOPENO', 'GSCO', 'GSTO', 'GVJO', 'GNT1O', 'GNT2O', 'GNT3O',
    'LSCO', 'LSTO', 'LVJO', 'LNT1O', 'LNT2O', 'LNT3O',
    'PWDOPENS', 'PWDSCS', 'PWDSTS', 'PWDOBCS', 'PWDROBCS', 'PWDRSCS', 'PWDRSTS', 'PWDOPENH', 'PWDOPENO',
    'DEFOPENS', 'DEFSCS', 'DEFSTS', 'DEFOBCS', 'DEFROBCS', 'DEFRSCS', 'DEFRSTS', 'DEFOPENH', 'DEFOPENO',
    'TFWS', 'EWS', 'ORPHAN', 'MI'
}

def clean_categories(raw_tokens):
    cleaned = []
    i = 0
    while i < len(raw_tokens):
        token = raw_tokens[i].strip()
        if not token:
            i += 1
            continue
            
        if token not in STANDARD_CATEGORIES and i + 1 < len(raw_tokens):
            next_token = raw_tokens[i+1].strip()
            combined = token + next_token
            if combined in STANDARD_CATEGORIES:
                cleaned.append(combined)
                i += 2
                continue
                
        cleaned.append(token)
        i += 1
    return cleaned

def decompose_category(code, quota):
    # Determine gender
    if code.startswith('G') and len(code) > 2:
        gender = 'OP'
        clean_code = code[1:]
    elif code.startswith('L') and len(code) > 2:
        gender = 'F'
        clean_code = code[1:]
    else:
        gender = 'OP'
        clean_code = code

    # Determine class
    if 'PWD' in clean_code:
        klass = 'PWD'
        clean_code = clean_code.replace('PWD', '')
    elif 'DEF' in clean_code:
        klass = 'DEF'
        clean_code = clean_code.replace('DEF', '')
    else:
        if quota:
            quota_upper = quota.upper()
            if "HOME UNIVERSITY" in quota_upper:
                klass = "Home University"
            elif "OTHER THAN HOME UNIVERSITY" in quota_upper:
                klass = "Other than HU"
            elif "MINORITY" in quota_upper:
                klass = "Minority"
            else:
                klass = "State Level"
        else:
            klass = "State Level"

    # Remove R reservation prefix
    if clean_code.startswith('R') and len(clean_code) > 2:
        clean_code = clean_code[1:]

    # Remove trailing S, H, O if they represent State, Home, Other than Home
    # but NOT for EWS or TFWS
    if (clean_code.endswith('S') or clean_code.endswith('H') or clean_code.endswith('O')) and clean_code not in ['EWS', 'TFWS']:
        clean_code = clean_code[:-1]

    # Map category names
    if clean_code == 'OPEN' or clean_code == 'UR':
        category = 'OPEN'
    elif clean_code == 'OBC':
        category = 'OBC'
    elif clean_code == 'SC':
        category = 'SC'
    elif clean_code == 'ST':
        category = 'ST'
    elif clean_code == 'EWS':
        category = 'EWS'
    elif clean_code == 'TFWS':
        category = 'TFWS'
    elif clean_code == 'SBC':
        category = 'SBC'
    elif clean_code in ['VJ', 'VJ/DT', 'VJD', 'VJDT', 'VJS', 'VJH', 'VJO']:
        category = 'VJ/DT'
    elif 'NT1' in clean_code or 'NT-1' in clean_code or 'NTA' in clean_code:
        category = 'NT-1'
    elif 'NT2' in clean_code or 'NT-2' in clean_code or 'NTB' in clean_code:
        category = 'NT-2'
    elif 'NT3' in clean_code or 'NT-3' in clean_code or 'NTC' in clean_code:
        category = 'NT-3'
    elif 'NT' in clean_code:
        category = 'NT'
    else:
        category = clean_code

    return category, klass, gender

def parse_page_spatially(page):
    words = page.get_text("words")
    if not words:
        return []
        
    lines = []
    current_line = []
    current_y = -1
    sorted_words = sorted(words, key=lambda w: (w[1], w[0]))
    for w in sorted_words:
        if current_y == -1:
            current_y = w[1]
            current_line.append(w)
        elif abs(w[1] - current_y) <= 3:
            current_line.append(w)
        else:
            lines.append(current_line)
            current_line = [w]
            current_y = w[1]
    if current_line:
        lines.append(current_line)
        
    partitions = []
    for line in lines:
        line_sorted = sorted(line, key=lambda w: w[0])
        line_str = " ".join([w[4] for w in line_sorted]).strip()
        y0 = min(w[1] for w in line_sorted)
        y1 = max(w[3] for w in line_sorted)
        
        inst_match = re.match(r'^(\d{4})\s*-\s*(.*)$', line_str)
        if inst_match:
            partitions.append({'type': 'institute', 'code': inst_match.group(1), 'name': inst_match.group(2).strip(), 'y0': y0, 'y1': y1})
            continue
            
        course_match = re.match(r'^(\d{9})\s*-\s*(.*)$', line_str)
        if course_match:
            partitions.append({'type': 'course', 'code': course_match.group(1), 'name': course_match.group(2).strip(), 'y0': y0, 'y1': y1})
            continue
            
        if line_str.startswith("Status:"):
            status_text = line_str.replace("Status:", "").strip()
            partitions.append({'type': 'status', 'name': status_text, 'y0': y0, 'y1': y1})
            continue
            
        if "Seats Allotted to" in line_str or line_str == "State Level" or line_str == "Minority Seats Allotted to Minority Candidates":
            partitions.append({'type': 'quota', 'name': line_str, 'y0': y0, 'y1': y1})
            continue

    records = []
    course_parts = [p for p in partitions if p['type'] == 'course']
    if not course_parts:
        return []
        
    for i, cp in enumerate(course_parts):
        y_start = cp['y0']
        y_end = course_parts[i+1]['y0'] if i + 1 < len(course_parts) else 800.0
        
        inst = None
        for p in reversed(partitions):
            if p['type'] == 'institute' and p['y0'] < y_start:
                inst = p['name']
                break
                
        status = None
        quota = None
        for p in partitions:
            if p['y0'] >= y_start and p['y0'] < y_end:
                if p['type'] == 'status':
                    status = p['name']
                elif p['type'] == 'quota':
                    quota = p['name']
                    
        section_words = [w for w in words if w[1] >= y_start and w[3] < y_end]
        cat_words = [w for w in section_words if w[4] in ['GOPENS', 'GOPENH', 'GOPENO', 'LOPENS', 'LOPENH', 'LOPENO']]
        if not cat_words:
            continue
            
        cat_ys = sorted(list(set([w[1] for w in cat_words])))
        for cy in cat_ys:
            band_words = [w for w in section_words if w[1] >= cy - 5 and w[3] <= cy + 18]
            band_words = [w for w in band_words if w[4] != "Stage"]
            
            columns = []
            for w in sorted(band_words, key=lambda x: x[0]):
                x0, y0, x1, y1, word = w[0], w[1], w[2], w[3], w[4]
                added = False
                for col in columns:
                    col_x0 = min(x[0] for x in col)
                    col_x1 = max(x[2] for x in col)
                    if abs(x0 - col_x1) < 8 or (x0 >= col_x0 - 5 and x0 <= col_x1 + 5):
                        col.append(w)
                        added = True
                        break
                if not added:
                    columns.append([w])
                    
            cat_cols = []
            for col in columns:
                col_sorted = sorted(col, key=lambda x: x[1])
                cat_name = "".join([x[4] for x in col_sorted]).strip()
                col_x0 = min(x[0] for x in col_sorted)
                col_x1 = max(x[2] for x in col_sorted)
                col_center = (col_x0 + col_x1) / 2
                cat_cols.append({'name': cat_name, 'center': col_center, 'x0': col_x0, 'x1': col_x1})
                
            rank_line_y = None
            for w in sorted(section_words, key=lambda x: (x[1], x[0])):
                if w[1] > cy + 12 and w[1] < cy + 30 and w[4] in ['I', 'II']:
                    rank_line_y = w[1]
                    break
                    
            if rank_line_y is None:
                continue
                
            r_words = [w for w in section_words if abs(w[1] - rank_line_y) <= 3 and w[4] not in ['I', 'II']]
            
            col_data = {c['name']: {'rank': None, 'col': c} for c in cat_cols}
            
            for rw in r_words:
                rx_center = (rw[0] + rw[2]) / 2
                nearest_col = min(cat_cols, key=lambda c: abs(c['center'] - rx_center))
                if abs(nearest_col['center'] - rx_center) < 20:
                    val = rw[4].strip()
                    if val.isdigit():
                        col_data[nearest_col['name']]['rank'] = int(val)
                        
            for cat_name, data in col_data.items():
                if data['rank'] is not None:
                    records.append({
                        'institute': inst,
                        'branch': cp['name'],
                        'status': status,
                        'quota': quota,
                        'category_code': cat_name,
                        'rank': data['rank']
                    })
                    
    return records

def main():
    pdf_path = "mht_cet_cap1_2023.pdf"
    if not os.path.exists(pdf_path):
        print(f"Error: PDF file {pdf_path} not found.")
        sys.exit(1)
        
    print("Opening PDF and starting parse...")
    doc = fitz.open(pdf_path)
    total_pages = len(doc)
    print(f"Total pages to process: {total_pages}")
    
    parsed_records = []
    
    # Process pages
    for idx in range(total_pages):
        if idx % 100 == 0:
            print(f"Processing page {idx}/{total_pages}...")
        try:
            page_records = parse_page_spatially(doc[idx])
            parsed_records.extend(page_records)
        except Exception as e:
            print(f"Error parsing page {idx+1}: {e}")
            
    print(f"Parsing complete. Extracted {len(parsed_records)} raw records.")
    
    # Connect to database
    db_path = "josaa_data.db"
    if not os.path.exists(db_path):
        print(f"Error: Database {db_path} not found.")
        sys.exit(1)
        
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    # Delete old MH records
    print("Deleting existing state = 'MH' records from state_dte_cutoff_2026...")
    cursor.execute("DELETE FROM state_dte_cutoff_2026 WHERE state = 'MH'")
    
    # Prepare inserts
    print("Preparing inserts into state_dte_cutoff_2026...")
    insert_sql = """
        INSERT INTO state_dte_cutoff_2026 (
            state, round, institute_name, branch, category, class, gender, domicile, jk_residents, jk_migrants, opening_rank, closing_rank, institute_type
        ) VALUES (
            'MH', 'Round 1', ?, ?, ?, ?, ?, 'Y', 'N', 'N', NULL, ?, ?
        )
    """
    
    db_rows = []
    for r in parsed_records:
        cat_code = r['category_code']
        quota = r['quota']
        
        # Decompose category code
        category, klass, gender = decompose_category(cat_code, quota)
        
        db_rows.append((
            r['institute'],
            r['branch'],
            category,
            klass,
            gender,
            r['rank'],
            r['status']
        ))
        
    # Execute batch inserts
    print(f"Inserting {len(db_rows)} records...")
    cursor.executemany(insert_sql, db_rows)
    conn.commit()
    
    # Get database status
    count = cursor.execute("SELECT count(*), state FROM state_dte_cutoff_2026 GROUP BY state").fetchall()
    print("\n=== Database Cutoff Records Count by State ===")
    for c in count:
        print(f"State: {c[1]}, Count: {c[0]}")
        
    conn.close()
    print("Successfully populated Maharashtra (MHT CET) cutoffs.")

if __name__ == "__main__":
    main()
