from pathlib import Path
root=Path(__file__).resolve().parent
src=root/'src'
page=(src/'index.html').read_text(encoding='utf-8')
for name in ['style.css','art.js','main.js']:
    tag='style' if name.endswith('.css') else 'script'
    ref='<link rel="stylesheet" href="style.css">' if tag=='style' else '<script src="'+name+'"></script>'
    page=page.replace(ref,'<'+tag+'>\n'+(src/name).read_text(encoding='utf-8')+'\n</'+tag+'>')
(root/'Polka.html').write_text(page,encoding='utf-8')
