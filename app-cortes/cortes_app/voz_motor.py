"""Motor de voz local: roda DENTRO do ambiente separado do clonador (dados/voz/motor/<motor>/venv), nunca no app.

Por que separado: os modelos de voz precisam do PyTorch (~1,5 GB) e de versões fixas de bibliotecas que brigariam com
as do app. Assim o app continua leve; o motor só é instalado quando a pessoa pede, e "Remover" apaga tudo.

Este arquivo usa só a biblioteca padrão + o modelo: nada de importar cortes_app (o ambiente do motor não tem o app).

  python voz_motor.py pedido.json

pedido.json: {"motor": "chatterbox"|"qwen3", "acao": "baixar"|"gerar", "referencia": "...wav", "ref_texto": "...",
              "partes": ["frase 1", ...], "saida": "pasta", "semente": 7, "threads": 0}
Saída (uma linha por evento, no stdout): "PROG <feitas> <total>", "PRONTO <arquivo.wav> <segundos>" e no fim
"FIM <json>" ou "ERRO <mensagem>".
"""
import json
import os
import sys
import time
import traceback


def _diz(*a):
    print(*a, flush=True)


def _chatterbox(p):
    import soundfile as sf
    import torch
    from chatterbox.mtl_tts import ChatterboxMultilingualTTS
    m = ChatterboxMultilingualTTS.from_pretrained(device="cpu")
    if p["acao"] == "baixar":
        return []
    saidas = []
    for i, txt in enumerate(p["partes"]):
        torch.manual_seed(int(p.get("semente", 7)) + i)
        t0 = time.time()
        wav = m.generate(txt, language_id="pt", audio_prompt_path=p["referencia"], exaggeration=0.5,
                         cfg_weight=0.5)
        arq = os.path.join(p["saida"], f"parte_{i:03d}.wav")
        sf.write(arq, wav.squeeze(0).cpu().numpy(), m.sr)   # soundfile: no Windows o torchaudio.save pode não ter backend
        saidas.append(arq)
        _diz("PRONTO", arq, round(time.time() - t0, 1))
        _diz("PROG", i + 1, len(p["partes"]))
    return saidas


def _qwen3(p):
    import soundfile as sf
    import torch
    from qwen_tts import Qwen3TTSModel
    m = Qwen3TTSModel.from_pretrained(p.get("repo") or "Qwen/Qwen3-TTS-12Hz-0.6B-Base", device_map="cpu",
                                      dtype=torch.float32)
    if p["acao"] == "baixar":
        return []
    saidas = []
    for i, txt in enumerate(p["partes"]):
        torch.manual_seed(int(p.get("semente", 7)) + i)
        t0 = time.time()
        kw = {"ref_text": p["ref_texto"]} if p.get("ref_texto") else {"x_vector_only_mode": True}
        # teto de quadros (12 por segundo): o padrão (8192) deixa o modelo "falar sozinho" por minutos se desandar
        kw["max_new_tokens"] = int(max(120, len(txt) / 12.0 * 12 * 2.2))
        wavs, sr = m.generate_voice_clone(text=txt, language="Portuguese", ref_audio=p["referencia"], **kw)
        arq = os.path.join(p["saida"], f"parte_{i:03d}.wav")
        sf.write(arq, wavs[0], sr)
        saidas.append(arq)
        _diz("PRONTO", arq, round(time.time() - t0, 1))
        _diz("PROG", i + 1, len(p["partes"]))
    return saidas


MOTORES = {"chatterbox": _chatterbox, "qwen3": _qwen3}


def main():
    with open(sys.argv[1], encoding="utf-8") as f:
        p = json.load(f)
    n = int(p.get("threads") or 0)
    if n > 0:
        try:
            import torch
            torch.set_num_threads(n)
        except Exception:  # noqa: BLE001
            pass
    try:
        saidas = MOTORES[p["motor"]](p)
        _diz("FIM", json.dumps({"arquivos": saidas}))
    except Exception as e:  # noqa: BLE001
        sys.stderr.write(traceback.format_exc())
        msg = str(e).replace("\n", " ")[:400]
        if isinstance(e, MemoryError) or "out of memory" in msg.lower():
            msg = "Faltou memória (RAM) para o modelo de voz. Feche outros programas e tente de novo."
        _diz("ERRO", msg)
        sys.exit(1)


if __name__ == "__main__":
    main()
