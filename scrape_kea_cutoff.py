import fitz
import re
import sqlite3
import os

KCET_BRANCH_MAP = {
    'AI': 'Artificial Intelligence',
    'AR': 'Architecture',
    'CE': 'Civil Engineering',
    'CS': 'Computer Science and Engineering',
    'EC': 'Electronics and Communication Engineering',
    'EE': 'Electrical and Electronics Engineering',
    'IE': 'Information Science and Engineering',
    'ME': 'Mechanical Engineering',
    'ST': 'Silk Technology',
    'TX': 'Textile Technology',
    'BT': 'Biotechnology',
    'CA': 'CS (AI & Machine Learning)',
    'CB': 'Computer Science and Business Systems',
    'CD': 'Computer Science and Design',
    'CY': 'Computer Science and Engineering (Cyber Security)',
    'DS': 'Computer Science and Engineering (Data Science)',
    'AD': 'Artificial Intelligence and Data Science',
    'AE': 'Aeronautical Engineering',
    'AS': 'Aerospace Engineering',
    'AG': 'Agricultural Engineering',
    'AU': 'Automobile Engineering',
    'EI': 'Electronics and Instrumentation Engineering',
    'ET': 'Electronics and Telecommunication Engineering',
    'IM': 'Industrial Engineering & Management',
    'SE': 'Aerospace Engineering',
    'MD': 'Medical Electronics Engineering',
    'BM': 'Bio-Medical Engineering',
    'BP': 'Bachelor of Urban & Regional Planning',
    'BD': 'Bachelor of Design',
    'CH': 'Chemical Engineering',
    'PH': 'Pharm D',
    'OP': 'Ophthalmic Technology',
    'PT': 'Physiotherapy',
    'BS': 'B.Sc (Agri)',
    'BH': 'B.H.Sc',
    'FS': 'Food Science',
    'FT': 'Food Technology',
    'EX': 'Electronics and Computer Engineering',
}

def parse_kea_page(page):
    words = page.get_text("words")
    if not words:
        return []
        
    lines = {}
    for w in words:
        y = round(w[1], 1)
        found = False
        for ly in lines:
            if abs(y - ly) <= 3:
                lines[ly].append(w)
                found = True
                break
        if not found:
            lines[y] = [w]
            
    sorted_ys = sorted(lines.keys())
    
    col_x_coords = {
        '1G': 205.5, '1K': 241.5, '1R': 277.5,
        '2AG': 310.5, '2AK': 346.5, '2AR': 382.5,
        '2BG': 418.5, '2BK': 454.5, '2BR': 490.5,
        '3AG': 526.5, '3AK': 562.5, '3AR': 598.5,
        '3BG': 634.5, '3BK': 670.5, '3BR': 706.5,
        'GM': 745.5, 'GMK': 778.5, 'GMR': 814.5,
        'SCG': 850.5, 'SCK': 886.5, 'SCR': 922.5,
        'STG': 958.5, 'STK': 994.5, 'STR': 1030.5
    }
    
    sorted_cols = sorted(col_x_coords.keys(), key=lambda k: col_x_coords[k])
    
    records = []
    current_college_code = None
    current_college_name = None
    
    for ly in sorted_ys:
        line_words = sorted(lines[ly], key=lambda x: x[0])
        line_str = " ".join([w[4] for w in line_words]).strip()
        
        college_code_match = None
        for w in line_words:
            if re.match(r'^E\d{3}$', w[4].strip()) and w[0] > 90 and w[0] < 130:
                college_code_match = w[4].strip()
                break
                
        if college_code_match:
            current_college_code = college_code_match
            code_w_idx = [i for i, w in enumerate(line_words) if w[4].strip() == college_code_match][0]
            current_college_name = " ".join([w[4] for w in line_words[code_w_idx+1:]]).strip()
            continue
            
        if "GMK" in line_str and "STR" in line_str:
            continue
            
        if len(line_words) > 0:
            first_word = line_words[0]
            if abs(first_word[0] - 82.5) < 5 and len(first_word[4]) == 2 and first_word[4].isupper():
                branch_code = first_word[4]
                
                for col_name in sorted_cols:
                    cx = col_x_coords[col_name]
                    
                    matching_word = None
                    for w in line_words:
                        val_str = w[4].strip()
                        if val_str.isdigit() and w[0] >= 190:
                            if w[0] - 5 <= cx <= w[2] + 5:
                                matching_word = w
                                break
                                
                    if matching_word:
                        val_str = matching_word[4].strip()
                        
                        covered_cols = []
                        for c_name in sorted_cols:
                            ccx = col_x_coords[c_name]
                            if matching_word[0] - 5 <= ccx <= matching_word[2] + 5:
                                covered_cols.append(c_name)
                                
                        if len(covered_cols) > 1:
                            col_index = covered_cols.index(col_name)
                            str_len = len(val_str)
                            chunk_size = str_len // len(covered_cols)
                            chunks = [val_str[i*chunk_size:(i+1)*chunk_size] for i in range(len(covered_cols))]
                            if col_index < len(chunks):
                                val_to_use = chunks[col_index]
                            else:
                                val_to_use = val_str
                        else:
                            val_to_use = val_str
                            
                        if val_to_use.isdigit():
                            records.append({
                                'college_code': current_college_code,
                                'college_name': current_college_name,
                                'branch': branch_code,
                                'category': col_name,
                                'rank': int(val_to_use)
                            })
                            
    return records

def decompose_category(col_name):
    # Determine category and class
    # 1G, 1K, 1R, 2AG...
    if col_name == 'GM':
        return 'GM', 'General'
    elif col_name == 'GMK':
        return 'GM', 'Kannada Medium'
    elif col_name == 'GMR':
        return 'GM', 'Rural'
        
    match = re.match(r'^([123][AB]|SC|ST)([GKR])$', col_name)
    if match:
        cat = match.group(1)
        cls_char = match.group(2)
        
        cls_map = {'G': 'General', 'K': 'Kannada Medium', 'R': 'Rural'}
        cls = cls_map.get(cls_char, 'General')
        return cat, cls
        
    return col_name, 'General'

def main():
    db_path = 'josaa_data.db'
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    # Delete old KA entries
    print("Deleting old KA records...")
    cursor.execute("DELETE FROM state_dte_cutoff_2026 WHERE state = 'KA'")
    conn.commit()
    
    files_to_process = [
        ('kea_cutoff_r1.pdf', 'Round 1'),
        ('kea_cutoff_r3.pdf', 'Second Extended Round')
    ]
    
    total_inserted = 0
    
    for filename, round_name in files_to_process:
        if not os.path.exists(filename):
            print(f"Warning: File {filename} not found, skipping.")
            continue
            
        print(f"Parsing {filename} ({round_name})...")
        doc = fitz.open(filename)
        round_records = []
        
        for idx in range(len(doc)):
            page_recs = parse_kea_page(doc[idx])
            round_records.extend(page_recs)
            
        print(f"Extracted {len(round_records)} raw records from {filename}.")
        
        db_rows = []
        for r in round_records:
            cat, cls = decompose_category(r['category'])
            full_branch = KCET_BRANCH_MAP.get(r['branch'], r['branch'])
            full_inst = f"{r['college_code']} - {r['college_name']}"
            
            # Schema: state, round, institute_name, branch, category, class, gender, domicile, jk_residents, jk_migrants, opening_rank, closing_rank, institute_type
            db_rows.append((
                'KA',
                round_name,
                full_inst,
                full_branch,
                cat,
                cls,
                'OP',
                'Y',
                'N',
                'N',
                None,
                r['rank'],
                'State Government / Private'
            ))
            
        cursor.executemany("""
            INSERT INTO state_dte_cutoff_2026 VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, db_rows)
        conn.commit()
        total_inserted += len(db_rows)
        print(f"Inserted {len(db_rows)} records for {round_name}.")
        
    # Check counts
    cursor.execute("SELECT count(*) FROM state_dte_cutoff_2026 WHERE state = 'KA'")
    count = cursor.fetchone()[0]
    print(f"\nCompleted! Total KA records in database: {count}")
    conn.close()

if __name__ == "__main__":
    main()
