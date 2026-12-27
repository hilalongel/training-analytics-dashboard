"""Produce artificial training rows from a fixed seed. No input files are read."""
from datetime import datetime, timedelta
from pathlib import Path
from random import Random
from openpyxl import Workbook

NAMES = (
    'DİJİTAL BECERİLER', 'Workplace Safety', 'Data Literacy', 'Project Planning',
    'Quality Basics', 'Giving Feedback', 'First Aid', 'Effective Meetings',
    'Visual Reporting', 'Customer Care', 'Process Mapping', 'Communication',
    'Spreadsheet Basics', 'Data Protection', 'Time Management', 'Risk Awareness',
    'Team Coordination', 'Technical Writing', 'Service Design', 'Problem Solving',
    'Presentation Skills', 'Change Management', 'Conflict Resolution', 'Team Leadership'
)
COLUMNS = ['Eğitim Kodu','Eğitim','Organizasyon','Sicil Numarası',
           'Eğitime Başlama Tarihi','Eğitimi Bitirme Tarihi','Durum']


def generate():
    rng = Random(57073)
    for employee in range(1,601):
        home = (employee-1) % 12
        # Two common courses, six individual choices and a wider elective pool.
        pool = list(range(2,24))
        rng.shuffle(pool)
        recurring = [0,1] + pool[:6]
        for step in range(24):
            year, month = divmod(step,12)
            course = recurring[month] if month < 8 else pool[6+4*year+month-8]
            # Three shared codes and one spelling variant exercise the mapping logic.
            code = course-1 if course in (1,7,15) else course
            title = NAMES[course]
            if course==0 and employee%8==0:
                title = 'DIJITAL BECERILER'
            org = (home + int(employee%9==0 and year==1))%12
            start = datetime(2025+year, month+1, rng.randint(1,24), rng.randint(8,15))
            end = start + timedelta(hours=rng.choice([1,2,3,4,6]))
            # Status is an explicit field. These timestamps describe a scheduled window.
            threshold = .04 + .025*(org%4) + .12*(course in (2,5,12)) + .08*(step>=21)
            score = rng.random()
            status = 'Tamamlandı' if score>=threshold else ('Başlamadı' if score<threshold*.42 else 'Devam ediyor')
            yield [f'SYN-C{code:02}',title,f'Demo Unit {org+1:02}',f'SYN-E{employee:04}',start,end,status]


if __name__=='__main__':
    output = Path(__file__).resolve().parents[1]/'data'/'synthetic_training.xlsx'
    output.parent.mkdir(exist_ok=True)
    wb = Workbook(write_only=True)
    wb.properties.creator = 'Synthetic training demo'
    sheet = wb.create_sheet('Synthetic')
    sheet.append(COLUMNS)
    for row in generate():
        sheet.append(row)
    wb.save(output)
