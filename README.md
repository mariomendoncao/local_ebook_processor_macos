Processador Local de eBook (PyQt6)

Aplicativo desktop (macOS) para carregar um PDF, pré‑visualizar o texto por página, selecionar/excluir páginas ou intervalos, limpar e mesclar o texto continuamente (removendo números de página e corrigindo quebras), dividir em blocos de ~N páginas em pontos inteligentes e exportar cada bloco em PDF ou TXT.

Tecnologias
- PyQt6 (GUI)
- pdfplumber (extração de texto)
- pypdf (metadados/inspeção de PDF)
- reportlab (PDFs limpos de saída)

Instruções de Uso (PT‑BR)

Pré‑requisitos
- macOS, Python 3.9+ (recomendado 3.10/3.11)
- Ambiente virtual opcional

Instalação
1) Criar e ativar o venv
   python3 -m venv .venv
   source .venv/bin/activate
2) Instalar dependências
   pip install -r requirements.txt

Como executar
   python -m app.main

Fluxo de trabalho
- Abrir PDF: botão “Abrir PDF” na barra superior e escolha o arquivo.
- Pré‑visualização: a lista da esquerda mostra as páginas; clique para ver o texto à direita.
- Incluir/Excluir páginas:
  - Desmarque páginas individuais (checkbox) para excluí‑las do processamento.
  - Use “Início/Fim” e os botões “Incluir intervalo”/“Excluir intervalo” para aplicar a um intervalo (ex.: 5–20).
- Opções de saída:
  - “Páginas por arquivo”: alvo de ~N páginas por arquivo (padrão 50). O app ajusta o corte para o ponto de pontuação/quebra de parágrafo mais próximo para não quebrar frases.
  - “Formato de exportação”: escolha PDF ou TXT (apenas um de cada vez).
- Exportar: clique em “Exportar”, escolha a pasta de destino e aguarde a geração.

O que o app faz
- Extrai texto por página (pdfplumber) e exibe no painel de preview.
- Limpa o texto: remove números de página (algorítmico), corrige quebras de linha e espaços, mantém pontuação.
- Mescla o texto continuamente (sem separação por página) e divide em blocos inteligentes (~N páginas cada), cortando apenas em pontuação (., !, ?, ;) ou quebra de parágrafo.
- Gera PDFs limpos (reportlab) ou arquivos .txt, conforme a opção selecionada.

Saída gerada
- Arquivos: <arquivo_original>_clean_block01.pdf (ou .txt), depois block02, etc.
- PDFs gerados são “texto limpo” (não mantém o layout original), adequados para leitura/TTS.

Testes
- Rodar testes unitários:
  PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v

Subir no GitHub
1) Inicializar repositório Git
   git init
   git add .
   git commit -m "Projeto inicial: app PyQt6 para limpeza e exportação de PDF/TXT"

2) Criar repositório remoto
   Opção A (GitHub CLI):
     gh repo create <seu-usuario>/<nome-repo> --public --source . --remote origin --push
   Opção B (via site):
     - Crie o repositório no GitHub.
     - Depois associe o remoto e faça push:
       git remote add origin git@github.com:<seu-usuario>/<nome-repo>.git
       git branch -M main
       git push -u origin main

Saída
- Nome base: <arquivo_original>_clean_block01.pdf (e .txt se habilitado), block02, etc.
- PDFs são “texto limpo” (não mantém o layout/original), focados em leitura/uso por TTS.

Dicas e Limitações
- Remoção de número de página é heurística (ex.: “12”, “xii”, “Page 9”, “12/345”). Se seu PDF tiver cabeçalho/rodapé atípico, pode ser necessário ajustar as regras.
- Hifenização comum no fim da linha é desfeita (“examp-\nle” → “example”).
- Se quiser um preview do texto limpo antes de exportar, posso adicionar uma aba de “Preview Limpo”.
