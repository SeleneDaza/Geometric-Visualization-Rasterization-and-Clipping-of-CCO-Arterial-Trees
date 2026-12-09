# Visualização 3D Avançada de Árvores CCO: Visibilidade, Iluminação e Ray Tracing (TP2)

Aplicação interativa em Python para visualização científica 2D e 3D de árvores arteriais geradas por *Constrained Constructive Optimization* (CCO), evoluindo o visualizador do TP1 com representação geométrica por tubos triangulados, remoção de superfícies escondidas, fontes de luz e sombreamento, transparência com ordenação por profundidade, mapeamento de textura, seleção por Ray Casting, módulo de Ray Tracing e análise científica.

---

## Integrantes do Grupo
* Arian Selene Daza Ochoa
* Bianca Barreto Leme
* Karina Miyu Kinukawa

---

## Tecnologia Gráfica e Dependências

* **Linguagem:** Python 3.12+
* **Tecnologia gráfica principal:** PyVista (sobre VTK/OpenGL2) integrado à GUI Qt via `pyvistaqt` e `PySide6`.
* **Bibliotecas e versões testadas:**
  * `PySide6==6.12.1`
  * `pyvista==0.49.3`
  * `pyvistaqt==0.14.1`
  * `vtk==9.7.2`
  * `numpy==2.5.5`
  * `matplotlib==3.11.2`
  * `pillow==13.0.0` (opcional para geração de animações GIF)

---

## Instalação e Execução

1. Crie e ative um ambiente virtual na raiz do repositório:
```bash
python3 -m venv .venv
source .venv/bin/activate
```

2. Instale as dependências:
```bash
pip install -r requirements.txt
```

3. Execute a aplicação principal:
```bash
python src/main.py
```

4. Execute a suíte de testes unitários:
```bash
python -m unittest discover -s tests -v
```

---

## Localização Esperada dos Arquivos VTK

* Árvores 2D: `data/2D/` (ex.: `tree2D_Nterm008.vtk` até `tree2D_Nterm256.vtk`)
* Árvores 3D: `data/3D/` (ex.: `tree3D_Nterm016.vtk` até `tree3D_Nterm512.vtk`)

Também é possível carregar outros arquivos ou pastas `.vtk` diretamente pelos botões **Adicionar arquivos** e **Adicionar pasta** na barra lateral.

---

## Estrutura do Projeto

```text
├── src/
│   ├── main.py
│   ├── core/
│   │   └── loader.py
│   ├── visualization/
│   │   ├── geometry.py              # Geração da malha tubular 3D triangulada
│   │   ├── arterial_renderer.py     # Pipeline de renderização 2D e 3D
│   │   ├── viewer_3d.py             # Visualizador 3D integrado
│   │   ├── viewer_2d.py             # Visualizador 2D (TP1)
│   │   ├── affine_transform.py      # Matrizes homogêneas 2D/3D
│   │   ├── transparency.py          # Alpha Blending (equação Over)
│   │   ├── textures.py              # Coordenadas UV, texturas procedurais e bilinear filtering
│   │   ├── ray_casting.py           # Raio P(t)=O+tD e interseção raio-cilindro
│   │   ├── ray_tracer.py            # Mini Ray Tracer recursivo (sombras e reflexões)
│   │   └── scientific_analysis.py   # Filtro por raio, destaque de vasos e métricas
│   ├── visibility/
│   │   ├── backface_culling.py      # Critério N·V > 0 e culling em VTK
│   │   ├── z_buffer.py              # Controle de Depth Test e simulação didática
│   │   └── painter.py               # Ordenação por profundidade (Painter's Algorithm)
│   ├── lighting/
│   │   ├── lights.py                # Luz pontual e direcional configurável
│   │   └── shading.py               # Flat, Gouraud, Phong e modelo local
│   ├── rasterization/               # Bresenham e Scanline (TP1)
│   ├── clipping/                    # Cohen-Sutherland, Liang-Barsky, Sutherland-Hodgman (TP1)
│   └── interface/
│       ├── main_window.py
│       ├── visualization_surface.py
│       ├── transform_panel.py
│       ├── didactic_panel.py
│       └── ray_tracing_dialog.py
├── data/
├── tests/
├── report/
│   ├── relatorio.tex
│   └── figures/
├── presentation/
│   ├── apresentacao.tex
│   └── figures/
└── demo/
    └── video.gif
```

---

## Controles de Teclado e Mouse

### Modo 3D
* **Arrastar com botão esquerdo:** Rotacionar câmera ao redor da árvore arterial.
* **Pressionar `L` (ativar/desativar modo luz):** Alterna o modo de deslocamento da fonte de luz (arraste com o botão esquerdo para mover a luz na cena; pressione `L` ou `Esc` para voltar à rotação normal da câmera).
* **Scroll vertical do mouse:** Zoom In / Zoom Out.
* **Scroll horizontal do mouse:** Translação lateral no plano da câmera.
* **Clique esquerdo simples (com Ray Casting ativo):** Seleciona o vaso intersectado por $\mathbf{P}(t) = \mathbf{O} + t\mathbf{D}$ e exibe seus atributos.
* **Painel "Transformar cena":** Sliders de translação, rotação, escala, 4 vistas predefinidas (`Isométrica`, `Superior`, `Frontal`, `Lateral`) e projeção ortográfica/perspectiva.
* **`Alt + Setas / PageUp / PageDown`:** Translação incremental nos eixos X, Y e Z.

### Modo 2D (TP1 preservado)
* **`I`:** Inspetor de artérias (Bresenham).
* **`R`:** Delimitação de ROI (Scanline Fill).
* **`C` / `E`:** Recorte de segmentos (Cohen-Sutherland / Liang-Barsky) e destaque externo.
* **`H`:** Recorte poligonal (Sutherland-Hodgman).

---

## Roteiro Mínimo para Teste das Funcionalidades (TP2)

1. **Carregar árvore CCO 3D:** Inicie a aplicação, selecione `tree3D_Nterm064.vtk` (ou `tree3D_Nterm512.vtk`) e clique em **Carregar modelo**. Observe a malha tubular triangulada, as métricas geométricas na seção **Informações do modelo** e a codificação por cor/espessura em **Aparência e escala**.
2. **Navegar pela cena:** Rotacione com o mouse, aplique zoom e abra **Transformar cena** para alternar entre as vistas predefinidas e projeção perspectiva/ortográfica.
3. **Alternar técnicas de visibilidade:** Abra a seção **Visibilidade e transparência**, ative/desative **Back-Face Culling** (observando a contagem ao vivo de faces $\mathbf{N} \cdot \mathbf{V} > 0$), desmarque **Z-Buffer (Depth Test)** para observar artefatos de oclusão, e ative **Painter's Algorithm** para restaurar a ordenação back-to-front.
4. **Mudar iluminação e sombreamento:** Abra **Iluminação e sombreamento**, alterne entre **Flat**, **Gouraud** e **Phong**, mude o tipo de luz (`Pontual` / `Direcional`), ajuste intensidade e $k_d$, $k_s$, brilho ($n$), e mova a luz pelos sliders X/Y/Z ou pressionando **`L`** para ativar o modo de arraste na tela 3D.
5. **Testar transparência (Opcional):** Em **Visibilidade e transparência**, selecione `0.60` ou `0.25` e alterne **Painter's Algorithm** para observar o impacto da ordem de desenho na composição alfa.
6. **Visualizar texturas (Opcional):** Abra **Texturas, Ray Casting e Tracing**, selecione **Plano de referência**, **Domínio de perfusão** ou **Superfície dos vasos** e alterne **Bilinear Filtering**.
7. **Selecionar vaso por Ray Casting (Opcional):** Na mesma seção, marque **Selecionar vaso por clique**, clique em qualquer segmento da árvore para destacá-lo e visualizar seu raio, comprimento e distância paramétrica $t$.
8. **Executar demo de Ray Tracing e extras (Opcional):** Clique em **Abrir demo de Ray Tracing** para comparar Ray Casting vs. Ray Tracing (sombras + reflexões). Em **Análise científica e captura**, ajuste **Raio mín./máx.**, ative **Destacar maiores vasos** ou clique em **Exportar captura (PNG)**.

---

## Implementação Própria vs. Bibliotecas

| Funcionalidade | Implementado pelo Grupo | Executado por Biblioteca (PyVista/VTK/PySide6) |
| :--- | :--- | :--- |
| **Leitura VTK e cena base** | Análise de dimensão por SVD, contagem de segmentos e métricas vasculares (`loader.py`, `scientific_analysis.py`). | Parsing `.vtk` e buffers de malha (`pyvista.read`). |
| **Geometria tubular 3D** | Escalonamento relativo de raios (`_effective_tube_radii`) e atribuição escalar por célula (`geometry.py`). | Extrusão de tubos triangulados, tampas e normais (`pv.Line.tube`, `compute_normals`). |
| **Back-Face Culling** | Cálculo explícito em NumPy de centróides, normais e sinal de $\mathbf{N} \cdot \mathbf{V}$ (`compute_backface_visibility`). | Descarte em GPU via `actor.prop.culling = "back"`. |
| **Z-Buffer (Depth Test)** | Simulador didático em software (`simulate_z_buffer_test`) e controle de render passes para comparação visual. | Teste de profundidade em hardware OpenGL / `vtkRenderStepsPass`. |
| **Painter's Algorithm** | Ordenação back-to-front explícita em NumPy sobre objetos e células triangulares (`sort_by_depth`, `sort_polydata_by_depth`). | Rasterização ordenada dos triângulos submetidos ao pipeline OpenGL. |
| **Iluminação e Sombreamento** | Equação local de Phong em Python (`compute_phong_illumination`) e controle paramétrico de luzes/materiais. | Interpolação Flat/Gouraud/Phong em shaders VTK e objeto `pv.Light`. |
| **Transparência (Alpha)** | Equação Over e composição por camadas em Python (`alpha_composite`, `compose_layers`). | Mistura de fragmentos em framebuffer OpenGL (`vtkTranslucentPass`). |
| **Mapeamento de Textura** | Geração de texturas procedurais, coordenadas UV planares/esféricas e interpolação bilinear em CPU (`sample_bilinear`). | Aplicação de textura em GPU e flag `texture.interpolate`. |
| **Ray Casting (Picking 3D)** | Construção do raio $\mathbf{P}(t)=\mathbf{O}+t\mathbf{D}$ e teste analítico raio-cilindro finito (`intersect_ray_cylinder`). | Transformação inversa tela-mundo (`DisplayToWorld`) da câmera VTK. |
| **Ray Tracing (Demo)** | Motor completo em Python/NumPy: raios primários, sombras, reflexões recursivas e Phong (`ray_tracer.py`). | Exibição da imagem RGB resultante em diálogo `PySide6`. |
| **Interface e Visualização 2D** | Bresenham, Scanline, Cohen-Sutherland, Liang-Barsky, Sutherland-Hodgman e matrizes homogêneas (TP1). | Widgets Qt (`PySide6`) e viewport (`pyvistaqt.QtInteractor`). |
