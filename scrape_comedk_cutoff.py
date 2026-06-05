import fitz
import re
import sqlite3
import os

COMEDK_BRANCH_MAP = {
    'AD': 'Artificial Intelligence and Data Science',
    'AE': 'Aeronautical Engineering',
    'AG': 'Agricultural Engineering',
    'AI': 'Artificial Intelligence and Machine Learning',
    'AL': 'Agricultural Engineering',
    'AR': 'Automation & Robotics Engineering',
    'AS': 'Aerospace Engineering',
    'AU': 'Automobile Engineering',
    'AVE': 'Automotive Engineering',
    'BD': 'Bachelor of Design',
    'BM': 'Bio-Medical Engineering',
    'BP': 'Bachelor of Urban & Regional Planning',
    'BT': 'Biotechnology',
    'CA': 'CS (AI & Machine Learning)',
    'CB': 'Computer Science and Business Systems',
    'CBD': 'Computer Science & Technology (Big Data)',
    'CD': 'Computer Science and Design',
    'CE': 'Civil Engineering',
    'CH': 'Chemical Engineering',
    'CS': 'Computer Science and Engineering',
    'CY': 'Computer Science and Engineering (Cyber Security)',
    'DS': 'Computer Science and Engineering (Data Science)',
    'EC': 'Electronics and Communication Engineering',
    'EE': 'Electrical and Electronics Engineering',
    'EI': 'Electronics and Instrumentation Engineering',
    'ET': 'Electronics and Telecommunication Engineering',
    'IM': 'Industrial Engineering & Management',
    'SE': 'Aerospace Engineering',
    'MD': 'Medical Electronics Engineering',
    'TX': 'Textile Technology',
    'ST': 'Silk Technology',
    'CG': 'Computer Science and Design',
    'CI': 'CS (AI & Machine Learning)',
    'CSD': 'Computer Science & Technology (Devops)',
    'CST': 'Computer Science & Technology',
    'EIE': 'Electronics and Instrumentation Engineering',
    'INT': 'Information Technology',
    'MR': 'Marine Engineering',
    'MT': 'Mechatronics Engineering',
    'VLS': 'VLSI Design & Technology'
}

def parse_comedk_page(page):
    words = page.get_text("words")
    if not words:
        return [], []
        
    # Find branch columns in header (y < 165)
    header_words = [w for w in words if w[1] < 165]
    
    branch_headers = []
    for w in header_words:
        txt = w[4].strip()
        match = re.match(r'^([A-Z]{2,3})-$', txt)
        if match:
            code = match.group(1)
            branch_headers.append({'code': code, 'center': (w[0]+w[2])/2})
        elif '-' in txt:
            parts = txt.split('-')
            if len(parts[0]) in [2, 3] and parts[0].isupper():
                code = parts[0]
                branch_headers.append({'code': code, 'center': (w[0]+w[2])/2})
                
    if not branch_headers:
        exclude = {'CUT', 'OFF', 'RANKS', 'COMEDK', 'AFTER', 'ALLOTMENT', 'COLLEGE', 'CODE', 'NAME', 'SEAT', 'CATEGORY', 'GEN', 'KKR', 'GM'}
        for w in header_words:
            txt = w[4].strip().upper()
            if len(txt) in [2, 3] and txt.isalpha() and txt not in exclude and w[1] > 40:
                branch_headers.append({'code': txt, 'center': (w[0]+w[2])/2})
                
    branch_headers = sorted(branch_headers, key=lambda c: c['center'])
    
    unique_cols = []
    for col in branch_headers:
        exists = False
        for uc in unique_cols:
            if abs(uc['center'] - col['center']) < 15:
                exists = True
                break
        if not exists:
            unique_cols.append(col)
            
    rows = []
    for w in words:
        txt = w[4].strip()
        if re.match(r'^E\d{3}$', txt) and w[0] < 75:
            y = w[1]
            cat_word = None
            for cw in words:
                if abs(cw[1] - y) <= 3 and cw[4].strip() in ['GM', 'KKR']:
                    cat_word = cw
                    break
            if cat_word:
                name_words = [nw for nw in words if abs(nw[1] - y) <= 3 and nw[0] > w[2] and nw[2] < cat_word[0]]
                name_words_sorted = sorted(name_words, key=lambda x: x[0])
                college_name = " ".join([nw[4] for nw in name_words_sorted]).strip()
                
                rows.append({
                    'code': txt,
                    'name': college_name,
                    'category': cat_word[4].strip(),
                    'y': y
                })
                
    records = []
    for r in rows:
        y_level = r['y']
        row_words = [w for w in words if abs(w[1] - y_level) <= 3 and w[4].strip().isdigit() and w[0] > 350]
        
        for rw in row_words:
            val = int(rw[4].strip())
            rx_center = (rw[0] + rw[2]) / 2
            
            if unique_cols:
                nearest_col = min(unique_cols, key=lambda c: abs(c['center'] - rx_center))
                if abs(nearest_col['center'] - rx_center) < 25:
                    records.append({
                        'college_code': r['code'],
                        'college_name': r['name'],
                        'category': r['category'],
                        'branch': nearest_col['code'],
                        'rank': val
                    })
                    
    return records, unique_cols

def main():
    db_path = 'josaa_data.db'
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    # Delete old COMEDK entries
    print("Deleting old COMEDK records...")
    cursor.execute("DELETE FROM state_dte_cutoff_2026 WHERE state = 'COMEDK'")
    conn.commit()
    
    files_to_process = [
        ('comedk_cutoff_r1.pdf', 'Round 1'),
        ('comedk_cutoff_r3.pdf', 'Round 3')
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
            page_recs, _ = parse_comedk_page(doc[idx])
            round_records.extend(page_recs)
            
        print(f"Extracted {len(round_records)} raw records from {filename}.")
        
        db_rows = []
        for r in round_records:
            full_branch = COMEDK_BRANCH_MAP.get(r['branch'], r['branch'])
            full_inst = f"{r['college_code']} - {r['college_name']}"
            
            # Quota/Domicile mapping:
            # GM -> All India (AI), KKR -> State quota (Y)
            domicile = 'AI' if r['category'] == 'GM' else 'Y'
            
            # Schema: state, round, institute_name, branch, category, class, gender, domicile, jk_residents, jk_migrants, opening_rank, closing_rank, institute_type
            db_rows.append((
                'COMEDK',
                round_name,
                full_inst,
                full_branch,
                r['category'],
                'State Level',
                'OP',
                domicile,
                'N',
                'N',
                None,
                r['rank'],
                'Private Engineering College'
            ))
            
        cursor.executemany("""
            INSERT INTO state_dte_cutoff_2026 VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, db_rows)
        conn.commit()
        total_inserted += len(db_rows)
        print(f"Inserted {len(db_rows)} records for {round_name}.")
        
    # Check counts
    cursor.execute("SELECT count(*) FROM state_dte_cutoff_2026 WHERE state = 'COMEDK'")
    count = cursor.fetchone()[0]
    print(f"\nCompleted! Total COMEDK records in database: {count}")
    conn.close()

if __name__ == "__main__":
    main()
