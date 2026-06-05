import requests
import urllib3
from bs4 import BeautifulSoup
import sqlite3
import time

def clean_rank(val_str):
    if not val_str:
        return None
    val_str = val_str.strip().split('.')[0] # Remove decimal part if present
    if val_str.isdigit():
        return int(val_str)
    return None

def scrape_uptac():
    urllib3.disable_warnings()
    session = requests.Session()
    session.headers.update({
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
    })
    
    url = "https://admissions.nic.in/UPTAC/Applicant/report/orcrreport.aspx?enc=yVQCIiq12npg+pcvNJRdc/GVj72fs6Ji6wxGDt/K6WxOUJfHn2OTQgIkrZZ4Gmhy"
    
    rounds = ['Round 1', 'Round 2', 'Round 3', 'Round 4']
    all_records = []
    
    # 1. First GET request to initialize session and extract viewstate
    print("Initializing session and fetching initial viewstate...")
    res = session.get(url, verify=False, timeout=30)
    
    soup = BeautifulSoup(res.text, 'html.parser')
    vs = soup.find('input', {'id': '__VIEWSTATE'}).get('value')
    vsg = soup.find('input', {'id': '__VIEWSTATEGENERATOR'}).get('value')
    ev = soup.find('input', {'id': '__EVENTVALIDATION'}).get('value')
    tsm = soup.find('input', {'id': '_TSM_HiddenField_'}).get('value') if soup.find('input', {'id': '_TSM_HiddenField_'}) else ''
    
    submit_btn = soup.find('input', {'type': 'submit'})
    submit_name = submit_btn.get('name') if submit_btn else 'ctl00$ContentPlaceHolder1$btnSubmit'
    
    for round_name in rounds:
        print(f"\nScraping {round_name} from UPTAC portal...")
        
        post_data = {
            '__EVENTTARGET': '',
            '__EVENTARGUMENT': '',
            '__VIEWSTATE': vs,
            '__VIEWSTATEGENERATOR': vsg,
            '__EVENTVALIDATION': ev,
            '_TSM_HiddenField_': tsm,
            'ctl00$hdnSecKey': '',
            'ctl00$ContentPlaceHolder1$ddlroundno': round_name,
            'ctl00$ContentPlaceHolder1$ddlInstCd': '0',   # All Institute
            'ctl00$ContentPlaceHolder1$ddlProgram': '0',  # All Program
            'ctl00$ContentPlaceHolder1$ddlCat': '0',      # All Category
            submit_name: 'Submit'
        }
        
        # Retry up to 3 times for transient errors
        for attempt in range(3):
            try:
                res_post = session.post(url, data=post_data, verify=False, timeout=60)
                res_post.raise_for_status()
                break
            except Exception as ex:
                print(f"  Attempt {attempt+1} failed: {ex}")
                time.sleep(3)
        else:
            print(f"  Failed to scrape {round_name} after 3 attempts.")
            continue
            
        # Parse the page
        soup_post = BeautifulSoup(res_post.text, 'html.parser')
        
        # Update viewstate for consecutive requests
        vs_el = soup_post.find('input', {'id': '__VIEWSTATE'})
        if vs_el:
            vs = vs_el.get('value')
        vsg_el = soup_post.find('input', {'id': '__VIEWSTATEGENERATOR'})
        if vsg_el:
            vsg = vsg_el.get('value')
        ev_el = soup_post.find('input', {'id': '__EVENTVALIDATION'})
        if ev_el:
            ev = ev_el.get('value')
            
        tables = soup_post.find_all('table')
        if not tables:
            print(f"  No tables found for {round_name}.")
            continue
            
        # Find the results table (usually has headers like 'Institute', 'Program', etc.)
        target_table = None
        for t in tables:
            headers = [th.text.strip().lower() for th in t.find_all(['th', 'td'])[:15]]
            if 'institute' in headers and 'program' in headers and 'closing rank' in headers:
                target_table = t
                break
                
        if not target_table:
            # Fallback to the first table
            target_table = tables[0]
            
        rows = target_table.find_all('tr')
        if len(rows) <= 1:
            print(f"  No data rows found for {round_name}.")
            continue
            
        print(f"  Found {len(rows)-1} rows. Parsing...")
        
        # Determine column indexes
        header_row = [c.text.strip().lower() for c in rows[0].find_all(['th', 'td'])]
        
        def get_col_idx(name):
            try:
                return header_row.index(name)
            except ValueError:
                # Try partial match
                for i, h in enumerate(header_row):
                    if name in h:
                        return i
                return -1
                
        inst_idx = get_col_idx('institute')
        prog_idx = get_col_idx('program')
        quota_idx = get_col_idx('quota')
        cat_idx = get_col_idx('category')
        gender_idx = get_col_idx('gender')
        op_idx = get_col_idx('opening')
        cl_idx = get_col_idx('closing')
        
        parsed_count = 0
        for r in rows[1:]:
            cells = r.find_all('td')
            if len(cells) < len(header_row):
                continue
                
            col_texts = [c.text.strip() for c in cells]
            
            inst_name = col_texts[inst_idx] if inst_idx != -1 else ""
            program = col_texts[prog_idx] if prog_idx != -1 else ""
            quota = col_texts[quota_idx] if quota_idx != -1 else ""
            category = col_texts[cat_idx] if cat_idx != -1 else ""
            gender_raw = col_texts[gender_idx] if gender_idx != -1 else ""
            op_rank = clean_rank(col_texts[op_idx]) if op_idx != -1 else None
            cl_rank = clean_rank(col_texts[cl_idx]) if cl_idx != -1 else None
            
            # Quota mapping: Home State -> Y, All India -> AI
            domicile = 'Y' if 'home' in quota.lower() else 'AI'
            
            # Gender mapping: Female Only -> F, Both -> OP
            gender = 'F' if 'female' in gender_raw.lower() else 'OP'
            
            all_records.append((
                'UP',
                round_name,
                inst_name,
                program,
                category,
                'State Level',
                gender,
                domicile,
                'N',
                'N',
                op_rank,
                cl_rank,
                'State Government / Private'
            ))
            parsed_count += 1
            
        print(f"  Successfully parsed {parsed_count} rows.")
        time.sleep(2) # Soft delay between rounds
        
    if not all_records:
        print("No records scraped. Exiting.")
        return
        
    # Connect and insert into database
    db_path = 'josaa_data.db'
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    print("\nDeleting existing UP cutoff records...")
    cursor.execute("DELETE FROM state_dte_cutoff_2026 WHERE state = 'UP'")
    conn.commit()
    
    print(f"Inserting {len(all_records)} UP records into state_dte_cutoff_2026...")
    cursor.executemany("""
        INSERT INTO state_dte_cutoff_2026 VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, all_records)
    conn.commit()
    
    # Check counts
    cursor.execute("SELECT count(*) FROM state_dte_cutoff_2026 WHERE state = 'UP'")
    count = cursor.fetchone()[0]
    print(f"Completed! Total UP records in database: {count}")
    conn.close()

if __name__ == "__main__":
    scrape_uptac()
