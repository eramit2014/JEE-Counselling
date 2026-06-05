import requests
import sqlite3
import re

def get_inst_type(name):
    name_lower = name.lower()
    if 'university department' in name_lower or 'anna university' in name_lower or 'ceg campus' in name_lower or 'mit campus' in name_lower:
        return 'University Department'
    elif 'government' in name_lower or 'govt' in name_lower:
        return 'Government'
    elif 'aided' in name_lower:
        return 'Government Aided'
    return 'Private Self-Financing'

def main():
    url = "https://raw.githubusercontent.com/puvicodes/TNEA-Data-CDN/main/tnea_colleges.js"
    print("Downloading TNEA cutoff data...")
    res = requests.get(url, timeout=30)
    res.raise_for_status()
    
    # Extract raw content: the raw tab-separated list is the longest segment inside backticks
    parts_js = res.text.split('`')
    if len(parts_js) < 2:
        print("Error: Could not parse JS backticks.")
        return
        
    raw_data = max(parts_js, key=len)
    lines = raw_data.strip().split('\n')
    
    db_rows = []
    skipped_headers = 0
    parsed_rows = 0
    
    for line in lines:
        line = line.strip()
        if not line:
            continue
        # Skip headers or comment lines
        if 'BC Cutoff' in line or 'Colleges Ranked' in line:
            skipped_headers += 1
            continue
            
        parts = line.split('\t')
        if len(parts) < 8:
            continue
            
        bc_str, oc_str, mbc_str, sc_str, st_str, branch, inst_name, code = parts[:8]
        code = code.strip()
        inst_name = inst_name.strip()
        branch = branch.strip()
        
        full_inst_name = f"{code} - {inst_name}" if code else inst_name
        inst_type = get_inst_type(inst_name)
        
        # Mappings for each category
        cutoffs = {
            'BC': bc_str.strip(),
            'OC': oc_str.strip(),
            'MBC': mbc_str.strip(),
            'SC': sc_str.strip(),
            'ST': st_str.strip()
        }
        
        for cat, val_str in cutoffs.items():
            if not val_str:
                continue
            try:
                cutoff_val = float(val_str)
                # Schema: state, round, institute_name, branch, category, class, gender, domicile, jk_residents, jk_migrants, opening_rank, closing_rank, institute_type
                db_rows.append((
                    'TN',
                    'General Cutoff',
                    full_inst_name,
                    branch,
                    cat,
                    'State Level',
                    'OP',
                    'Y',
                    'N',
                    'N',
                    None,
                    cutoff_val,
                    inst_type
                ))
            except ValueError:
                # In case of malformed strings
                continue
        
        parsed_rows += 1
        
    print(f"Parsed {parsed_rows} college-branch combinations. Generated {len(db_rows)} community records.")
    
    # Save to database
    db_path = "josaa_data.db"
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    print("Deleting old TNEA (TN) records if any exist...")
    cursor.execute("DELETE FROM state_dte_cutoff_2026 WHERE state = 'TN'")
    conn.commit()
    
    print(f"Inserting {len(db_rows)} TNEA records into state_dte_cutoff_2026...")
    cursor.executemany("""
        INSERT INTO state_dte_cutoff_2026 VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, db_rows)
    conn.commit()
    
    cursor.execute("SELECT count(*) FROM state_dte_cutoff_2026 WHERE state = 'TN'")
    count = cursor.fetchone()[0]
    print(f"Completed successfully! Total TN records in database: {count}")
    conn.close()

if __name__ == "__main__":
    main()
