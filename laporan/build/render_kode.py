from pygments import highlight
from pygments.lexers import PythonLexer, PostgresLexer
from pygments.formatters import ImageFormatter
R='/mnt/user-data/uploads/toko-kue-bigdat/'
def ambil(f,a,b): return open(R+f,encoding='utf-8').read().split('\n')[a-1:b]
def render(nama, potongan, lexer):
    # potongan: list of (file, start, end); antar potongan diberi baris '...'
    baris=[]; 
    for i,(f,a,b) in enumerate(potongan):
        if i: baris.append('    # ...')
        baris += ambil(f,a,b)
    kode='\n'.join(baris)
    fmt=ImageFormatter(style='friendly', font_name='DejaVu Sans Mono', font_size=15, line_numbers=False,
                       image_pad=18, line_pad=3)
    open(nama+'.png','wb').write(highlight(kode, lexer, fmt))
render('kode_api_cuaca',[('src/fetch_external_raw.py',32,66)],PythonLexer())
render('kode_api_libur',[('src/fetch_external_raw.py',68,84)],PythonLexer())
render('kode_quality_gate',[('src/etl_tasks.py',114,142)],PythonLexer())
render('kode_ddl_fakta',[('sql/02_dw.sql',105,122)],PostgresLexer())
render('kode_dag',[('dags/olilacakes_pipeline.py',22,22),('dags/olilacakes_pipeline.py',24,36),('dags/olilacakes_pipeline.py',39,55)],PythonLexer())
render('kode_ml_metrik',[('src/ml_pipeline.py',94,95),('src/ml_pipeline.py',99,116)],PythonLexer())
