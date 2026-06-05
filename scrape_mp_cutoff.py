import requests
from bs4 import BeautifulSoup
import sqlite3
import urllib3
import time

# Disable warnings for insecure requests
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

db_path = 'josaa_data.db'
url = "https://dte.mponline.gov.in/Portal/Services/OnlineCounselling/NW/Utilities/Citizen/frmYearWiseCutoff.aspx"

# Set up database connection
conn = sqlite3.connect(db_path)
cursor = conn.cursor()

# Create unified table if not exists
cursor.execute("""
    CREATE TABLE IF NOT EXISTS state_dte_cutoff_2026 (
        state TEXT,
        round TEXT,
        institute_name TEXT,
        branch TEXT,
        category TEXT,
        class TEXT,
        gender TEXT,
        domicile TEXT,
        jk_residents TEXT,
        jk_migrants TEXT,
        opening_rank INTEGER,
        closing_rank INTEGER,
        institute_type TEXT
    )
""")
conn.commit()

# Clean up existing MP records before inserting new ones
cursor.execute("DELETE FROM state_dte_cutoff_2026 WHERE state = 'MP'")
conn.commit()

headers = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
}

session = requests.Session()
session.headers.update(headers)

try:
    print("1. Performing GET request to DTE cutoff portal...")
    res = session.get(url, verify=False, timeout=30)
    res.raise_for_status()
    
    soup = BeautifulSoup(res.text, 'html.parser')
    vs = soup.find('input', {'id': '__VIEWSTATE'}).get('value')
    vsg = soup.find('input', {'id': '__VIEWSTATEGENERATOR'}).get('value')
    
    # 2. Post course = BE
    post_data1 = {
        '__EVENTTARGET': 'ddlCouns',
        '__EVENTARGUMENT': '',
        '__VIEWSTATE': vs,
        '__VIEWSTATEGENERATOR': vsg,
        '__VIEWSTATEENCRYPTED': '',
        'ddlCouns': 'BE',
        'drpInstType': '00',
        'drpDivision': '00',
        'DrpCity': '00',
        'ddlCollege': '00',
        'DrpBranches': '00',
        'ddlDom': '0',
        'ddlCat': '0',
        'ddlCls': '0'
    }
    
    print("2. Performing Course = BE postback...")
    res = session.post(url, data=post_data1, verify=False, timeout=30)
    res.raise_for_status()
    
    soup_post1 = BeautifulSoup(res.text, 'html.parser')
    vs = soup_post1.find('input', {'id': '__VIEWSTATE'}).get('value')
    vsg = soup_post1.find('input', {'id': '__VIEWSTATEGENERATOR'}).get('value')
    
    inst_types = ['GOVERNMENT AIDED', 'GOVERNMENT AUTONOMOUS', 'PRIVATE', 'SELF FINANCING', 'UNIVERSITY OWNED']
    scraped_total_count = 0
    
    # Loop over institute types
    for it in inst_types:
        print(f"Scraping type: {it}...")
        
        post_data2 = {
            '__EVENTTARGET': 'drpInstType',
            '__EVENTARGUMENT': '',
            '__VIEWSTATE': vs,
            '__VIEWSTATEGENERATOR': vsg,
            '__VIEWSTATEENCRYPTED': '',
            'ddlCouns': 'BE',
            'drpInstType': it,
            'drpDivision': '00',
            'DrpCity': '00',
            'ddlCollege': '00',
            'DrpBranches': '00',
            'ddlDom': '0',
            'ddlCat': '0',
            'ddlCls': '0'
        }
        
        # Retry up to 3 times in case of transient errors
        for attempt in range(3):
            try:
                res = session.post(url, data=post_data2, verify=False, timeout=45)
                res.raise_for_status()
                break
            except Exception as ex:
                print(f"  Attempt {attempt+1} failed for {it}: {ex}")
                time.sleep(2)
        else:
            print(f"  Failed to scrape {it} after 3 attempts.")
            continue
            
        soup_post2 = BeautifulSoup(res.text, 'html.parser')
        
        # Keep viewstate updated for consecutive postbacks
        vs_el = soup_post2.find('input', {'id': '__VIEWSTATE'})
        if vs_el:
            vs = vs_el.get('value')
        vsg_el = soup_post2.find('input', {'id': '__VIEWSTATEGENERATOR'})
        if vsg_el:
            vsg = vsg_el.get('value')
            
        table = soup_post2.find('table', {'id': 'GrdGetCollege'})
        if not table:
            print(f"  No table found for type {it}.")
            continue
            
        rows = table.find_all('tr', recursive=False)
        if not rows:
            tbody = table.find('tbody')
            if tbody:
                rows = tbody.find_all('tr', recursive=False)
                
        if len(rows) <= 1:
            print(f"  No data rows found for type {it}.")
            continue
            
        header_row = [c.text.strip().lower() for c in rows[0].find_all(['td', 'th'])]
        
        type_insert_count = 0
        
        for r in rows[1:]:
            cols = r.find_all('td', recursive=False)
            if len(cols) == 0:
                continue
                
            col_texts = [c.text.strip() for c in cols]
            
            # Map columns based on schema
            if len(cols) == 8: # Private Schema
                inst_name = col_texts[1]
                branch = col_texts[2]
                category = col_texts[3]
                cls = 'X' # Default: Nil
                gender = 'OP' # Default: Gender-Neutral
                domicile = 'Y' # Default: Yes (MP Domicile is typical default)
                jk_res = col_texts[4]
                jk_mig = col_texts[5]
                op_rank = int(col_texts[6]) if col_texts[6].isdigit() else None
                cl_rank = int(col_texts[7]) if col_texts[7].isdigit() else None
            elif len(cols) >= 11: # Standard Schema
                inst_name = col_texts[1]
                branch = col_texts[2]
                category = col_texts[3]
                cls = col_texts[4]
                gender = col_texts[5]
                domicile = col_texts[6]
                jk_res = col_texts[7]
                jk_mig = col_texts[8]
                op_rank = int(col_texts[9]) if col_texts[9].isdigit() else None
                cl_rank = int(col_texts[10]) if col_texts[10].isdigit() else None
            else:
                continue
                
            # Insert with state = 'MP' and round = 'Round 1'
            cursor.execute("""
                INSERT INTO state_dte_cutoff_2026 VALUES ('MP', 'Round 1', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (inst_name, branch, category, cls, gender, domicile, jk_res, jk_mig, op_rank, cl_rank, it))
            type_insert_count += 1
            scraped_total_count += 1
            
        conn.commit()
        print(f"  Scraped {type_insert_count} cutoff records.")
        time.sleep(1) # Soft delay
        
    print(f"\nSuccessfully populated database. Scraped {scraped_total_count} MP records into table state_dte_cutoff_2026.")
    
except Exception as e:
    print("General Scraper Error:", e)
finally:
    conn.close()
