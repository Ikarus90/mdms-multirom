# Usar o MDMS no Windows

> **Aviso:** esta versão **ainda não foi testada em um Windows real**. Ela roda o mesmo código Python do Linux. Se algo falhar,
> abra uma *issue* com a mensagem de erro.

## Opção 1 — Pacote pronto (precisa de Python)

1. Instale o **Python 3.10 ou mais novo** em <https://www.python.org/downloads/>. Na instalação, marque **"Add python.exe to PATH"**.
2. Baixe [`releases/windows/MDMS-Windows.zip`](../releases/windows/MDMS-Windows.zip) e **extraia** (clique direito → Extrair tudo). Não rode de dentro do zip.
3. Dê dois cliques em **`INICIAR-MDMS.bat`**.
   * Na primeira vez ele cria um ambiente (`.venv`) e instala Pillow e numpy (precisa de internet, ~1 minuto).
   * Depois abre a interface numa janela do Edge/Chrome (ou no navegador padrão). Fechando a janela, o programa se encerra em ~20 s.
4. Adicione os jogos (`.bin .md .gen .smd`), ajuste capas/fundo/sons e clique em **Gerar**. Salve a ROM (`N_in_1.bin`).
5. Linha de comando (depois de ter aberto o programa uma vez):
   `MDMS-CLI.bat -o saida.bin jogo1.bin jogo2.bin --cover 1=capa.png --bg fundo.png`

## Opção 2 — A partir do código (git)

```bat
git clone https://github.com/Ikarus90/mdms-multirom
cd mdms-multirom
python -m venv .venv
.venv\Scripts\python -m pip install pillow numpy
set PYTHONPATH=%CD%\app
.venv\Scripts\python -m mdms
```

CLI: `.venv\Scripts\python -m mdms cli --help`.

## Problemas comuns

| Sintoma | O que fazer |
|---|---|
| "Python não encontrado" | Reinstale o Python marcando *Add python.exe to PATH*, ou use `py -3` (o `.bat` tenta os dois). |
| Erro ao instalar Pillow/numpy | Confira a internet; tente `.venv\Scripts\python -m pip install pillow numpy` manualmente; use Python 3.10–3.13 de 64 bits. |
| Nada abre | Abra o `INICIAR-MDMS.bat` por um terminal (`cmd`) para ver as mensagens; a interface fica em `http://127.0.0.1:<porta>/`, que o programa imprime. |
| SmartScreen/antivírus reclama | Os `.bat` são texto simples; confira o conteúdo. O Python vem do instalador oficial. |
| Caminho em campo de pasta | Use `C:\Users\Seu Nome\Imagens` (barras `/` também funcionam). |

## Quer gerar um `.exe`?

Ainda não existe. Quem quiser continuar o projeto pode empacotar com **PyInstaller** (`pyinstaller --onefile -n MDMS app/mdms/__main__.py
--add-data "app/mdms/data;mdms/data" --add-data "app/mdms/static;mdms/static"`, rodando no Windows — ajuste os caminhos de dados) ou
com o Python embutido. Veja também o histórico do Git (commit "Adiciona versão para Windows") para scripts de um pacote portátil.
Pull requests são bem-vindos.
