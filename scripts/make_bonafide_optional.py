import sys
from pathlib import Path

# Setup paths
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from database import execute_db, query_db

def update_requirements():
    print("Updating scholarship_document_requirements to make BONAFIDE_CERT and STUDY_CERT optional...")
    execute_db("""
        UPDATE scholarship_document_requirements 
        SET is_mandatory = 0 
        WHERE document_type IN ('BONAFIDE_CERT', 'STUDY_CERT')
    """)
    rows = query_db("""
        SELECT scholarship_id, document_type, is_mandatory, instruction 
        FROM scholarship_document_requirements 
        WHERE document_type IN ('BONAFIDE_CERT', 'STUDY_CERT')
    """)
    for r in rows:
        print(f"  Scholarship {r['scholarship_id']} | {r['document_type']} -> is_mandatory = {r['is_mandatory']}")
    print(f"Total updated records checked: {len(rows)}")

if __name__ == "__main__":
    update_requirements()
