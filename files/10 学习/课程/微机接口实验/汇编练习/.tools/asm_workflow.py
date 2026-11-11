#!/usr/bin/env python3
"""Build MASM 5 DOS programs in an isolated ASCII-path DOSBox directory."""
from pathlib import Path
import os
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parent.parent
BIN = ROOT / '.tools' / 'bin'
OUTPUT = ROOT / '编译结果'
DOSBOX_X = '/opt/homebrew/bin/dosbox-x'
DOSBOX_STAGING = '/opt/homebrew/bin/dosbox-staging'


def read_log(path):
    if path.exists():
        return path.read_bytes().decode('cp437', errors='replace').strip()
    return ''


def build(source):
    if source.suffix.lower() != '.asm' or not source.is_file():
        raise RuntimeError('请先保存并打开一个 .asm 文件。')
    if not Path(DOSBOX_X).is_file():
        raise RuntimeError('找不到 DOSBox-X：' + DOSBOX_X)
    for name in ('MASM.EXE', 'LINK.EXE'):
        if not (BIN / name).is_file():
            raise RuntimeError('缺少工具：' + str(BIN / name))
    with tempfile.TemporaryDirectory(prefix='asm-lab-') as tmp:
        p = Path(tmp)
        shutil.copyfile(source, p / 'INPUT.ASM')
        for name in ('MASM.EXE', 'LINK.EXE'):
            shutil.copyfile(BIN / name, p / name)
        batch = ('@echo off\r\n'
                 'MASM INPUT; > ASM.LOG\r\n'
                 'if errorlevel 1 goto ASMFAIL\r\n'
                 'if not exist INPUT.OBJ goto ASMFAIL\r\n'
                 'LINK INPUT; > LINK.LOG\r\n'
                 'if errorlevel 1 goto LINKFAIL\r\n'
                 'if not exist INPUT.EXE goto LINKFAIL\r\n'
                 'echo OK > RESULT.TXT\r\n'
                 'goto END\r\n'
                 ':ASMFAIL\r\necho ASMFAIL > RESULT.TXT\r\ngoto END\r\n'
                 ':LINKFAIL\r\necho LINKFAIL > RESULT.TXT\r\n'
                 ':END\r\n')
        (p / 'BUILD.BAT').write_bytes(batch.encode('ascii'))
        env = os.environ.copy()
        env.update(SDL_VIDEODRIVER='dummy', SDL_AUDIODRIVER='dummy')
        cmd = [DOSBOX_X, '-noconsole', '-defaultconf', '-set', 'sdl output=surface',
               '-c', f'mount c "{p}"', '-c', 'c:', '-c', 'BUILD.BAT']
        with open(p / 'DOSBOX.LOG', 'wb') as log:
            proc = subprocess.Popen(cmd, env=env, stdout=log, stderr=subprocess.STDOUT)
            try:
                deadline = time.monotonic() + 45
                while not (p / 'RESULT.TXT').exists() and time.monotonic() < deadline and proc.poll() is None:
                    time.sleep(0.1)
                # The marker is written by DOS after MASM/LINK have completed.
                if (p / 'RESULT.TXT').exists():
                    time.sleep(0.2)
                else:
                    raise RuntimeError('DOSBox 未完成编译；请检查工具或重试。')
            finally:
                if proc.poll() is None:
                    proc.terminate()
                    try:
                        proc.wait(timeout=3)
                    except subprocess.TimeoutExpired:
                        proc.kill()
                        proc.wait()
        for title, filename in [('汇编', 'ASM.LOG'), ('链接', 'LINK.LOG')]:
            text = read_log(p / filename)
            if text:
                print(f'--- {title} ---\n{text}')
        result = read_log(p / 'RESULT.TXT')
        if result != 'OK' or not (p / 'INPUT.EXE').is_file():
            raise RuntimeError('汇编或链接失败；请根据上面的信息修改源码。')
        OUTPUT.mkdir(exist_ok=True)
        destination = OUTPUT / (source.stem + '.EXE')
        shutil.copyfile(p / 'INPUT.EXE', destination)
        print('\n编译成功：' + str(destination))
        return destination


def run(executable):
    if not Path(DOSBOX_STAGING).is_file():
        raise RuntimeError('找不到 DOSBox Staging：' + DOSBOX_STAGING)
    print('即将打开 DOSBox。程序运行完毕后可输入 exit 或关闭窗口。', flush=True)
    with tempfile.TemporaryDirectory(prefix='asm-run-') as tmp:
        p = Path(tmp)
        shutil.copyfile(executable, p / 'PROGRAM.EXE')
        subprocess.run([DOSBOX_STAGING, '--noprimaryconf', '--nolocalconf',
                        '-c', f'mount c "{p}"', '-c', 'c:', '-c', 'PROGRAM.EXE'],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)


def main():
    if len(sys.argv) != 3 or sys.argv[1] not in ('build', 'run'):
        raise RuntimeError('用法：asm_workflow.py build|run 源文件.asm')
    executable = build(Path(sys.argv[2]).expanduser().resolve())
    if sys.argv[1] == 'run':
        run(executable)


if __name__ == '__main__':
    try:
        main()
    except (RuntimeError, OSError) as exc:
        print('错误：' + str(exc), file=sys.stderr)
        sys.exit(1)
