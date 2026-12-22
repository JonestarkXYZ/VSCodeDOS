# Python local: environments/windows/venv/Scripts/python.exe (Linux: venv/bin/python).
"""Elegir el origen del aprendizaje antes de abrir el panel o separar el proceso."""
from datetime import datetime
import json
from pathlib import Path
import sys
import struct


def choose_start(args,settings,folder):
    """Nunca confundir pesos importados, reanudacion completa y una red nueva."""
    ask_source=not args.resume
    if args.new and (args.import_model or args.resume_from):
        raise ValueError('--new no se combina con --import-model ni --resume-from')
    if args.import_model or args.resume_from: return
    if args.new: return
    mode=settings.get('start_mode',fallback='ask').strip().lower()
    if mode not in ('ask','new','resume'): raise ValueError('start_mode: ask, new o resume')
    if not args.resume:
        if mode=='new': args.new=True; return
        if mode=='resume': args.resume=True
        else:
            if not sys.stdin.isatty():
                raise ValueError('Seleccion de inicio sin terminal: indica --new o --resume')
            preferred='1' if getattr(args,'model_version',0)==15 else '2'
            print('\nNAVIA: ORIGEN DEL ENTRENAMIENTO\n1. Continuar una IA guardada\n2. Desde cero')
            while True:
                answer=input(f'Elegir [{preferred}]: ').strip() or preferred
                if answer in ('1','2'): break
                print('Escribe 1 o 2.')
            if answer=='2': args.new=True; return
            args.resume=True
    # La carpeta actual conserva el estado completo. Los otros modelos son copias por fecha.
    options=[]; current=folder/'LAST.npz'
    if current.exists():
        stamp=datetime.fromtimestamp(current.stat().st_mtime).strftime('%Y-%m-%d %H:%M:%S')
        options.append((stamp,current))
    ai=Path(__file__).resolve().parents[2]/'logs/ai'; registry=ai/'MODELS.json'
    if registry.exists():
        saved=json.loads(registry.read_text(encoding='utf-8'))
        for entry in sorted(saved.get('history',[]),key=lambda row:row['mtime'],reverse=True):
            # Nunca ofrecer M/L como continuacion de N: sensores y acciones son distintos.
            model=ai/'MODELS'/entry['name']
            if not model.is_file(): continue
            with model.open('rb') as stream: header=stream.read(12)
            if len(header)!=12: continue
            version=struct.unpack_from('<I',header,8)[0]
            wanted=getattr(args,'model_version',12)
            if version!=wanted and (wanted,version) not in ((12,11),(15,14)): continue
            source=Path(entry.get('checkpoint',''))
            if (source.is_file() and [source.stat().st_mtime_ns,source.stat().st_size]==entry.get('signature')):
                path=source
            else:
                path=ai/'MODELS'/entry['name']
            if path.is_file() and all(path!=previous for _,previous in options):
                options.append((entry['label'],path))
    if not options: raise ValueError('No hay IA compatible con estos sensores/acciones para continuar; usa --new')
    index=0
    if ask_source and sys.stdin.isatty() and len(options)>1:
        print('\nIA GUARDADAS (FECHA Y HORA)')
        for number,(label,_) in enumerate(options,1): print(f'{number}. {label}')
        while True:
            answer=input('Elegir [1]: ').strip() or '1'
            if answer.isdigit() and 1<=int(answer)<=len(options):
                index=int(answer)-1; break
            print('Elige un numero de la lista.')
    label,path=options[index]
    if path.resolve()!=current.resolve():
        if path.suffix.lower()=='.npz': args.resume_from=path.resolve()
        else: args.import_model=path.resolve()
    print(f'IA elegida: {label}',flush=True)
