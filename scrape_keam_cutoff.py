import requests
import csv
import io
import sqlite3

def get_inst_type(type_char):
    if type_char == 'G':
        return 'Government'
    elif type_char == 'S':
        return 'Private Self-Financing'
    elif type_char == 'N':
        return 'Government Controlled Self-Financing'
    return 'Private'

def main():
    url = "https://raw.githubusercontent.com/Joel-Nickson/KEAM-College-Predictor-Django/master/final_data.csv"
    print("Downloading KEAM cutoff data...")
    res = requests.get(url, timeout=30)
    res.raise_for_status()
    
    f = io.StringIO(res.text)
    reader = csv.DictReader(f)
    
    categories = ['SM', 'EZ', 'MU', 'BH', 'LA', 'DV', 'VK', 'BX', 'KU', 'KN', 'SC', 'ST']
    db_rows = []
    
    parsed_rows = 0
    generated_records = 0
    
    for row in reader:
        code = row.get('Institution Code', '').strip()
        name = row.get('Institution Name', '').strip()
        course = row.get('Course', '').strip()
        type_char = row.get('Type', '').strip()
        
        if not name or not course:
            continue
            
        full_inst_name = f"{code} - {name}" if code else name
        inst_type = get_inst_type(type_char)
        
        for cat in categories:
            rank_str = row.get(cat, '').strip()
            if not rank_str:
                continue
                
            try:
                rank_val = int(rank_str)
                # If rank is 0, it means no allotment/vacant seat in that category
                if rank_val <= 0:
                    continue
                    
                # Schema: state, round, institute_name, branch, category, class, gender, domicile, jk_residents, jk_migrants, opening_rank, closing_rank, institute_type
                db_rows.append((
                    'KL',
                    'Round 1',
                    full_inst_name,
                    course,
                    cat,
                    'State Level',
                    'OP',
                    'Y',
                    'N',
                    'N',
                    None,
                    rank_val,
                    inst_type
                ))
                generated_records += 1
            except ValueError:
                continue
                
        parsed_rows += 1
        
    print(f"Parsed {parsed_rows} college-branch combinations. Generated {generated_records} community records.")
    
    # Save to database
    db_path = "josaa_data.db"
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    print("Deleting old KEAM (KL) records if any exist...")
    cursor.execute("DELETE FROM state_dte_cutoff_2026 WHERE state = 'KL'")
    conn.commit()
    
    print(f"Inserting {len(db_rows)} KEAM records into state_dte_cutoff_2026...")
    cursor.executemany("""
        INSERT INTO state_dte_cutoff_2026 VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, db_rows)
    conn.commit()
    
    cursor.execute("SELECT count(*) FROM state_dte_cutoff_2026 WHERE state = 'KL'")
    count = cursor.fetchone()[0]
    print(f"Completed successfully! Total KL records in database: {count}")
    conn.close()

if __name__ == "__main__":
    main()
