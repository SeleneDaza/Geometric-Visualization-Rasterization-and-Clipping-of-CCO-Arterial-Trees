from pathlib import Path

from PySide6.QtCore import QThread, QTimer, Signal, Qt
from PySide6.QtGui import QAction, QGuiApplication
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFrame,
    QStackedWidget,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSplitter,
    QVBoxLayout,
    QWidget,
    QSlider,
)

from interface.didactic_panel import CollapsibleSection
from interface.ray_tracing_dialog import RayTracingDialog
from interface.theme import THEME_COLORS, system_uses_dark_theme
from interface.visualization_surface import VisualizationSurface
from visualization.scientific_analysis import compute_vascular_metrics


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_FOLDER = PROJECT_ROOT / "data" / "3D"
DATA_2D_FOLDER = PROJECT_ROOT / "data" / "2D"


class _StartupLoadingScreen(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("startupLoading")
        self.set_dark_theme(system_uses_dark_theme())

        loading_layout = QVBoxLayout(self)
        loading_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        loading_layout.setContentsMargins(40, 40, 40, 40)

        self.loading_label = QLabel("Carregando aplicação...")
        self.loading_label.setWordWrap(True)
        self.loading_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.loading_indicator = QProgressBar()
        self.loading_indicator.setRange(0, 0)
        self.loading_indicator.setFixedWidth(220)
        self.loading_indicator.setTextVisible(False)

        loading_layout.addWidget(
            self.loading_label, alignment=Qt.AlignmentFlag.AlignCenter
        )
        loading_layout.addWidget(self.loading_indicator)

    def show_error(self, message):
        self.loading_label.setText(message)
        self.loading_indicator.hide()

    def set_dark_theme(self, dark):
        colors = THEME_COLORS[dark]
        self.setStyleSheet(f"""
            QWidget#startupLoading {{
                background: {colors["window"]};
            }}
            QLabel {{
                color: {colors["text"]};
                font-size: 15px;
                font-weight: 600;
            }}
            QProgressBar {{
                border: 1px solid {colors["border"]};
                border-radius: 4px;
                background: {colors["control"]};
            }}
            QProgressBar::chunk {{ background: {colors["accent"]}; }}
        """)


class _ApplicationInitializer(QThread):
    ready = Signal(object, object, object, object)
    failed = Signal(str)

    def run(self):
        try:
            from core.loader import ModelLoader
            from visualization.viewer_2d import Viewer2D
            from visualization.viewer_3d import Viewer3D

            DATA_FOLDER.mkdir(parents=True, exist_ok=True)
            DATA_2D_FOLDER.mkdir(parents=True, exist_ok=True)
            files = sorted(DATA_2D_FOLDER.glob("*.vtk"))
            files.extend(sorted(DATA_FOLDER.glob("*.vtk")))

            self.ready.emit(ModelLoader, Viewer2D, Viewer3D, files)
        except Exception as error:
            self.failed.emit(str(error))


class _ModelLoadWorker(QThread):
    model_loaded = Signal(int, str, object, object, object, object, int)
    model_failed = Signal(int, str, str)

    def __init__(self, request_id, file_path, loader_class, parent=None):
        super().__init__(parent)
        self.request_id = request_id
        self.file_path = file_path
        self.loader_class = loader_class

    def run(self):
        try:
            loader = self.loader_class(self.file_path)
            model = loader.get_model()
            statistics = loader.get_statistics()
            radius_range = loader.get_radius_range()
            dimension = loader.get_dimension()
            self.model_loaded.emit(
                self.request_id,
                self.file_path,
                loader,
                model,
                statistics,
                radius_range,
                dimension,
            )
        except Exception as error:
            self.model_failed.emit(
                self.request_id, self.file_path, str(error)
            )


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()

        self.setWindowTitle("Laboratório de Gráficos Arteriais")
        self.resize(1280, 780)
        self._dark_theme = system_uses_dark_theme()
        self._style_hints = QApplication.styleHints()
        self._style_hints.colorSchemeChanged.connect(
            self._system_theme_changed
        )
        self._apply_theme()

        self.loader = None
        self._loader_class = None
        self._active_load_id = 0
        self._model_workers = []
        self._current_dimension = None
        self._translation_actions = []

        self._create_interface()
        self._apply_theme()
        self._initialize_application()

    def _system_theme_changed(self, *_):
        self._apply_theme()

    def _apply_theme(self):
        self._dark_theme = system_uses_dark_theme()
        colors = THEME_COLORS[self._dark_theme]
        self.setStyleSheet(f"""
            QMainWindow {{ background: {colors["window"]}; }}
            QFrame#sidebar {{
                background: {colors["sidebar"]};
                border-right: 1px solid {colors["divider"]};
            }}
            QLabel {{ color: {colors["text"]}; font-size: 13px; }}
            QLabel#appTitle {{
                color: {colors["text"]};
                font-size: 17px;
                font-weight: 700;
            }}
            QLabel#sectionTitle {{
                color: {colors["accent"]};
                font-size: 13px;
                font-weight: 700;
                margin-top: 5px;
            }}
            QLabel#statusLabel {{ color: {colors["muted"]}; }}
            QPushButton {{
                min-height: 36px;
                padding: 0 10px;
                border: 1px solid {colors["border"]};
                border-radius: 7px;
                background: {colors["control"]};
                color: {colors["text"]};
                font-size: 13px;
                font-weight: 600;
            }}
            QPushButton:hover {{
                background: {colors["control_hover"]};
                border-color: {colors["accent"]};
            }}
            QPushButton:pressed {{ background: {colors["selection"]}; }}
            QComboBox {{
                min-height: 34px;
                border: 1px solid {colors["border"]};
                border-radius: 7px;
                padding: 0 8px;
                background: {colors["control"]};
                color: {colors["text"]};
            }}
            QComboBox:hover {{ border-color: {colors["accent"]}; }}
            QComboBox QAbstractItemView {{
                background: {colors["control"]};
                color: {colors["text"]};
                selection-background-color: {colors["selection"]};
                selection-color: {colors["selection_text"]};
            }}
            QCheckBox {{ color: {colors["text"]}; spacing: 8px; }}
            QCheckBox::indicator {{ width: 16px; height: 16px; }}
            QScrollArea {{ border: none; background: transparent; }}
            QScrollBar:vertical {{
                background: {colors["scrollbar"]};
                width: 8px;
                margin: 0;
            }}
            QScrollBar::handle:vertical {{
                background: {colors["scrollbar_handle"]};
                border-radius: 4px;
                min-height: 25px;
            }}
            QScrollBar::handle:vertical:hover {{
                background: {colors["accent"]};
            }}
        """)
        if hasattr(self, "_loading_screen"):
            self._loading_screen.set_dark_theme(self._dark_theme)
        if hasattr(self, "visualization_surface"):
            self.visualization_surface.set_dark_theme(self._dark_theme)
            self.visualization_surface.didactic_panel.set_dark_theme(
                self._dark_theme
            )
            self.visualization_surface.transform_panel.set_dark_theme(
                self._dark_theme
            )
        for section in getattr(self, "_sidebar_sections", ()):
            section.set_dark_theme(self._dark_theme)

    def _create_interface(self):
        self._root_stack = QStackedWidget()
        self.setCentralWidget(self._root_stack)

        self._loading_screen = _StartupLoadingScreen()
        self._root_stack.addWidget(self._loading_screen)

        central_widget = QWidget()
        main_layout = QHBoxLayout(central_widget)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setMinimumWidth(260)
        sidebar.setMaximumWidth(480)
        sidebar_layout = QVBoxLayout(sidebar)
        sidebar_layout.setContentsMargins(0, 0, 0, 0)
        sidebar_layout.setSpacing(0)
        sidebar_scroll_area = QScrollArea()
        sidebar_scroll_area.setWidgetResizable(True)
        sidebar_scroll_area.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAsNeeded
        )
        sidebar_scroll_area.setFrameShape(QFrame.Shape.NoFrame)
        sidebar_content = QWidget()
        sidebar_content_layout = QVBoxLayout(sidebar_content)
        sidebar_content_layout.setContentsMargins(14, 16, 14, 16)
        sidebar_content_layout.setSpacing(8)
        sidebar_scroll_area.setWidget(sidebar_content)
        sidebar_layout.addWidget(sidebar_scroll_area)

        self._thickness_timer = QTimer(self)
        self._thickness_timer.setSingleShot(True)
        self._thickness_timer.setInterval(45)
        self._thickness_timer.timeout.connect(
            lambda: self._update_thickness_scale(self.thickness_slider.value())
        )

        self._radius_filter_timer = QTimer(self)
        self._radius_filter_timer.setSingleShot(True)
        self._radius_filter_timer.setInterval(45)
        self._radius_filter_timer.timeout.connect(self._update_radius_filter)

        self._opacity_timer = QTimer(self)
        self._opacity_timer.setSingleShot(True)
        self._opacity_timer.setInterval(45)
        self._opacity_timer.timeout.connect(
            lambda: self._update_opacity(self.opacity_slider.value())
        )

        title = QLabel("Laboratório de Gráficos Arteriais")
        title.setObjectName("appTitle")
        sidebar_content_layout.addWidget(title)
        title.setWordWrap(True)

        model_title = QLabel("Modelo CCO")
        model_title.setObjectName("sectionTitle")
        sidebar_content_layout.addWidget(model_title)

        self.file_selector = QComboBox()
        sidebar_content_layout.addWidget(self.file_selector)

        self.load_button = QPushButton("Carregar modelo")
        self.load_button.clicked.connect(self.load_selected_model)
        sidebar_content_layout.addWidget(self.load_button)

        file_actions_row = QWidget()
        file_actions_layout = QHBoxLayout(file_actions_row)
        file_actions_layout.setContentsMargins(0, 0, 0, 0)
        file_actions_layout.setSpacing(6)
        self.browse_button = QPushButton("+ Arquivos")
        self.browse_button.clicked.connect(self.browse_file)
        self.directory_button = QPushButton("+ Pasta")
        self.directory_button.clicked.connect(self.browse_directory)
        file_actions_layout.addWidget(self.browse_button)
        file_actions_layout.addWidget(self.directory_button)
        sidebar_content_layout.addWidget(file_actions_row)

        self.status_label = QLabel("Preparando visualizadores...")
        self.status_label.setObjectName("statusLabel")
        self.status_label.setWordWrap(True)
        sidebar_content_layout.addWidget(self.status_label)

        def _make_section(section_title, expanded=False):
            body = QWidget()
            body_layout = QVBoxLayout(body)
            body_layout.setContentsMargins(2, 4, 2, 4)
            body_layout.setSpacing(6)
            section = CollapsibleSection(section_title, body)
            section.set_expanded(expanded)
            sidebar_content_layout.addWidget(section)
            return section, body_layout

        # 1. Informações e Métricas
        info_section, info_layout = _make_section(
            "Informações do modelo", expanded=True
        )
        self.info_label = QLabel("Nenhum modelo carregado.")
        self.info_label.setWordWrap(True)
        info_layout.addWidget(self.info_label)

        self.metrics_label = QLabel("")
        self.metrics_label.setObjectName("statusLabel")
        self.metrics_label.setWordWrap(True)
        info_layout.addWidget(self.metrics_label)

        # 2. Aparência e Escala
        appearance_section, appearance_layout = _make_section(
            "Aparência e escala", expanded=True
        )
        color_map_title = QLabel("Mapa de cores")
        color_map_title.setObjectName("sectionTitle")
        appearance_layout.addWidget(color_map_title)

        self.color_map_selector = QComboBox()
        self.color_map_selector.addItem("Viridis", "viridis")
        self.color_map_selector.addItem("HSV", "hsv")
        self.color_map_selector.addItem("RGB", "rgb")
        self.color_map_selector.currentIndexChanged.connect(
            self._update_color_map
        )
        appearance_layout.addWidget(self.color_map_selector)

        self.antialiasing_checkbox = QCheckBox("Ativar antialiasing (FXAA)")
        self.antialiasing_checkbox.setChecked(True)
        self.antialiasing_checkbox.setToolTip(
            "Aplica filtragem de subpixel para suavizar as artérias nos "
            "visualizadores 2D e 3D."
        )
        self.antialiasing_checkbox.toggled.connect(self._update_antialiasing)
        appearance_layout.addWidget(self.antialiasing_checkbox)

        thickness_title = QLabel("Diferença de grossura")
        thickness_title.setObjectName("sectionTitle")
        appearance_layout.addWidget(thickness_title)

        self.thickness_slider = QSlider(Qt.Orientation.Horizontal)
        self.thickness_slider.setRange(0, 200)
        self.thickness_slider.setValue(100)
        self.thickness_slider.setToolTip(
            "Ajusta a variação de espessura entre as artérias até 2.0x."
        )
        self.thickness_slider.valueChanged.connect(
            lambda _v: self._thickness_timer.start()
        )
        appearance_layout.addWidget(self.thickness_slider)

        # 3. Iluminação e Sombreamento (3D)
        lighting_section, lighting_layout = _make_section(
            "Iluminação e sombreamento", expanded=False
        )
        self.shading_title = QLabel("Modelo de sombreamento")
        self.shading_title.setObjectName("sectionTitle")
        lighting_layout.addWidget(self.shading_title)

        self.shading_selector = QComboBox()
        self.shading_selector.addItem("Flat", "flat")
        self.shading_selector.addItem("Gouraud", "gouraud")
        self.shading_selector.addItem("Phong", "phong")
        self.shading_selector.setCurrentIndex(2)
        self.shading_selector.setToolTip(
            "Seleciona o modelo de interpolação da iluminação."
        )
        self.shading_selector.currentIndexChanged.connect(self._update_shading)
        lighting_layout.addWidget(self.shading_selector)

        self.lighting_title = QLabel("Fonte de luz")
        self.lighting_title.setObjectName("sectionTitle")
        lighting_layout.addWidget(self.lighting_title)

        self.lighting_checkbox = QCheckBox("Ativar iluminação")
        self.lighting_checkbox.setChecked(True)
        self.lighting_checkbox.toggled.connect(self._update_lighting)
        lighting_layout.addWidget(self.lighting_checkbox)

        self.light_type_selector = QComboBox()
        self.light_type_selector.addItem("Luz Pontual", "positional")
        self.light_type_selector.addItem("Luz Direcional", "directional")
        self.light_type_selector.currentIndexChanged.connect(
            self._update_light_type
        )
        lighting_layout.addWidget(self.light_type_selector)

        self.light_marker_checkbox = QCheckBox("Mostrar marcador da luz")
        self.light_marker_checkbox.setChecked(True)
        self.light_marker_checkbox.toggled.connect(self._update_light_marker)
        lighting_layout.addWidget(self.light_marker_checkbox)

        self._lighting_extra_widgets = [
            self.light_type_selector,
            self.light_marker_checkbox,
        ]
        self.light_intensity_slider = self._add_3d_slider(
            lighting_layout,
            "Intensidade",
            0,
            200,
            100,
            lambda val: f"{val / 100:.2f}",
            self._update_light_intensity,
        )
        self.light_x_slider = self._add_3d_slider(
            lighting_layout,
            "Luz X",
            -200,
            200,
            -55,
            lambda val: f"{val / 100:.2f}",
            self._update_light_position,
        )
        self.light_y_slider = self._add_3d_slider(
            lighting_layout,
            "Luz Y",
            -200,
            200,
            65,
            lambda val: f"{val / 100:.2f}",
            self._update_light_position,
        )
        self.light_z_slider = self._add_3d_slider(
            lighting_layout,
            "Luz Z",
            -200,
            200,
            60,
            lambda val: f"{val / 100:.2f}",
            self._update_light_position,
        )
        self.diffuse_slider = self._add_3d_slider(
            lighting_layout,
            "Difusa (kd)",
            0,
            100,
            75,
            lambda val: f"{val / 100:.2f}",
            self._update_material_properties,
        )
        self.specular_slider = self._add_3d_slider(
            lighting_layout,
            "Especular (ks)",
            0,
            100,
            55,
            lambda val: f"{val / 100:.2f}",
            self._update_material_properties,
        )
        self.shininess_slider = self._add_3d_slider(
            lighting_layout,
            "Brilho (n)",
            5,
            120,
            32,
            lambda val: str(val),
            self._update_material_properties,
        )

        # 4. Visibilidade e Transparência (3D)
        visibility_section, visibility_layout = _make_section(
            "Visibilidade e transparência", expanded=False
        )
        self.visibility_title = QLabel("Remoção de superfícies")
        self.visibility_title.setObjectName("sectionTitle")
        visibility_layout.addWidget(self.visibility_title)

        self.backface_culling_checkbox = QCheckBox("Back-Face Culling (N·V > 0)")
        self.backface_culling_checkbox.setChecked(False)
        self.backface_culling_checkbox.toggled.connect(
            self._update_backface_culling
        )
        visibility_layout.addWidget(self.backface_culling_checkbox)

        self.z_buffer_checkbox = QCheckBox("Z-Buffer (Depth Test)")
        self.z_buffer_checkbox.setChecked(True)
        self.z_buffer_checkbox.toggled.connect(self._update_z_buffer)
        visibility_layout.addWidget(self.z_buffer_checkbox)

        self.painters_checkbox = QCheckBox("Painter's Algorithm (Back-to-Front)")
        self.painters_checkbox.setChecked(False)
        self.painters_checkbox.toggled.connect(self._update_painters)
        visibility_layout.addWidget(self.painters_checkbox)

        self.visibility_stats_label = QLabel("")
        self.visibility_stats_label.setObjectName("statusLabel")
        self.visibility_stats_label.setWordWrap(True)
        visibility_layout.addWidget(self.visibility_stats_label)

        self.transparency_title = QLabel("Transparência (Alpha Blending)")
        self.transparency_title.setObjectName("sectionTitle")
        visibility_layout.addWidget(self.transparency_title)

        self.opacity_slider = self._add_3d_slider(
            visibility_layout,
            "Opacidade (α)",
            10,
            100,
            100,
            lambda val: f"{val / 100:.2f}",
            lambda _v: self._opacity_timer.start(),
        )

        self.opacity_presets_row = QWidget()
        presets_layout = QHBoxLayout(self.opacity_presets_row)
        presets_layout.setContentsMargins(0, 0, 0, 0)
        presets_layout.setSpacing(6)
        for label_text, preset_val in (("1.00", 100), ("0.60", 60), ("0.25", 25)):
            btn = QPushButton(label_text)
            btn.setToolTip(f"Definir opacidade α = {label_text}")
            btn.clicked.connect(
                lambda _checked=False, v=preset_val: self.opacity_slider.setValue(v)
            )
            presets_layout.addWidget(btn)
        visibility_layout.addWidget(self.opacity_presets_row)

        # 5. Texturas, Ray Casting e Ray Tracing (3D)
        ray_texture_section, ray_texture_layout = _make_section(
            "Texturas, Ray Casting e Tracing", expanded=False
        )
        self.texture_title = QLabel("Mapeamento de textura")
        self.texture_title.setObjectName("sectionTitle")
        ray_texture_layout.addWidget(self.texture_title)

        self.texture_selector = QComboBox()
        self.texture_selector.addItem("Sem textura", "none")
        self.texture_selector.addItem("Plano de referência", "plane")
        self.texture_selector.addItem("Domínio de perfusão", "domain")
        self.texture_selector.addItem("Superfície dos vasos", "vessels")
        self.texture_selector.currentIndexChanged.connect(
            self._update_texture_target
        )
        ray_texture_layout.addWidget(self.texture_selector)

        self.bilinear_checkbox = QCheckBox("Bilinear Filtering")
        self.bilinear_checkbox.setChecked(True)
        self.bilinear_checkbox.toggled.connect(self._update_bilinear_filtering)
        ray_texture_layout.addWidget(self.bilinear_checkbox)

        self.ray_casting_title = QLabel("Ray Casting (Seleção por clique)")
        self.ray_casting_title.setObjectName("sectionTitle")
        ray_texture_layout.addWidget(self.ray_casting_title)

        self.ray_casting_checkbox = QCheckBox("Selecionar vaso por clique")
        self.ray_casting_checkbox.setChecked(False)
        self.ray_casting_checkbox.toggled.connect(self._update_ray_casting)
        ray_texture_layout.addWidget(self.ray_casting_checkbox)

        self.clear_ray_button = QPushButton("Limpar seleção de vaso")
        self.clear_ray_button.clicked.connect(self._clear_ray_picking)
        ray_texture_layout.addWidget(self.clear_ray_button)

        self.ray_casting_info_label = QLabel("Nenhum vaso selecionado.")
        self.ray_casting_info_label.setObjectName("statusLabel")
        self.ray_casting_info_label.setWordWrap(True)
        ray_texture_layout.addWidget(self.ray_casting_info_label)

        self.ray_tracing_title = QLabel("Ray Tracing (Demo)")
        self.ray_tracing_title.setObjectName("sectionTitle")
        ray_texture_layout.addWidget(self.ray_tracing_title)

        self.ray_tracing_button = QPushButton("Abrir demo de Ray Tracing")
        self.ray_tracing_button.clicked.connect(self._open_ray_tracing_demo)
        ray_texture_layout.addWidget(self.ray_tracing_button)

        # 6. Análise Científica e Exportação (3D)
        extras_section, extras_layout = _make_section(
            "Análise científica e captura", expanded=False
        )
        self.extras_title = QLabel("Filtro e destaque")
        self.extras_title.setObjectName("sectionTitle")
        extras_layout.addWidget(self.extras_title)

        self._extras_widgets = [self.extras_title]
        self.radius_min_slider = self._add_3d_slider(
            extras_layout,
            "Raio mín.",
            0,
            100,
            0,
            lambda val: f"{val}%",
            lambda _v: self._radius_filter_timer.start(),
        )
        self.radius_max_slider = self._add_3d_slider(
            extras_layout,
            "Raio máx.",
            0,
            100,
            100,
            lambda val: f"{val}%",
            lambda _v: self._radius_filter_timer.start(),
        )

        self.major_vessels_checkbox = QCheckBox(
            "Destacar maiores vasos (Top 15%)"
        )
        self.major_vessels_checkbox.setChecked(False)
        self.major_vessels_checkbox.toggled.connect(self._update_major_vessels)
        extras_layout.addWidget(self.major_vessels_checkbox)

        self.export_image_button = QPushButton("Exportar captura (PNG)")
        self.export_image_button.clicked.connect(self._export_3d_screenshot)
        extras_layout.addWidget(self.export_image_button)

        self._extras_widgets.extend(
            [
                self.major_vessels_checkbox,
                self.export_image_button,
                self.metrics_label,
            ]
        )

        self._sidebar_sections = [
            info_section,
            appearance_section,
            lighting_section,
            visibility_section,
            ray_texture_section,
            extras_section,
        ]
        self._3d_sections = [
            lighting_section,
            visibility_section,
            ray_texture_section,
            extras_section,
        ]
        for section in self._sidebar_sections:
            section.set_dark_theme(self._dark_theme)

        self._update_dimension_controls(None)

        sidebar_content_layout.addStretch()

        section_widths = []
        for section in self._sidebar_sections:
            section_widths.append(section.sizeHint().width())
            body_item = section.layout().itemAt(1)
            if body_item is not None and body_item.widget() is not None:
                section_widths.append(body_item.widget().sizeHint().width() + 28)

        required_width = max(section_widths + [sidebar_content.sizeHint().width()])
        default_sidebar_width = max(360, min(460, required_width + 24))
        sidebar.setMinimumWidth(260)

        self.visualization_surface = VisualizationSurface()
        self.main_splitter = QSplitter(Qt.Orientation.Horizontal)
        self.main_splitter.setHandleWidth(6)
        self.main_splitter.setChildrenCollapsible(False)
        self.main_splitter.addWidget(sidebar)
        self.main_splitter.addWidget(self.visualization_surface)
        self.main_splitter.setStretchFactor(0, 0)
        self.main_splitter.setStretchFactor(1, 1)
        self.main_splitter.setSizes(
            [default_sidebar_width, max(640, self.width() - default_sidebar_width)]
        )
        main_layout.addWidget(self.main_splitter)
        self._main_interface = central_widget
        self._root_stack.addWidget(self._main_interface)
        self._root_stack.setCurrentWidget(self._loading_screen)

        for label in self.findChildren(QLabel):
            label.setTextInteractionFlags(
                Qt.TextInteractionFlag.TextSelectableByMouse |
                Qt.TextInteractionFlag.TextSelectableByKeyboard
            )
            label.setCursor(Qt.CursorShape.IBeamCursor)

    def _connect_transform_controls(self):
        panel = self.visualization_surface.transform_panel
        panel.translation_changed.connect(
            lambda x, y, z: self.viewer_3d.set_transform_parameters(
                (x, y, z),
                tuple(slider.value() for slider in panel.rotation_sliders),
                panel.scale_slider.value() / 100,
            )
        )
        panel.rotation_changed.connect(
            lambda x, y, z: self.viewer_3d.set_transform_parameters(
                tuple(
                    slider.value() / 100
                    for slider in panel.translation_sliders
                ),
                (x, y, z),
                panel.scale_slider.value() / 100,
            )
        )
        panel.scale_changed.connect(
            lambda factor: self.viewer_3d.set_transform_parameters(
                tuple(
                    slider.value() / 100
                    for slider in panel.translation_sliders
                ),
                tuple(slider.value() for slider in panel.rotation_sliders),
                factor,
            )
        )
        panel.camera_view_changed.connect(self.viewer_3d.set_camera_view)
        panel.projection_changed.connect(
            self.viewer_3d.set_parallel_projection
        )
        panel.reset_requested.connect(self.viewer_3d.reset_transform)

        translations = (
            ("Alt+Left", 0, -10),
            ("Alt+Right", 0, 10),
            ("Alt+Down", 1, -10),
            ("Alt+Up", 1, 10),
            ("Alt+PageDown", 2, -10),
            ("Alt+PageUp", 2, 10),
        )

        def translation_shortcut(axis, step):
            return lambda: self._move_translation_slider(axis, step)

        for shortcut, axis, step in translations:
            action = QAction(self)
            action.setShortcut(shortcut)
            action.setShortcutContext(Qt.ShortcutContext.WindowShortcut)
            action.triggered.connect(translation_shortcut(axis, step))
            self.addAction(action)
            self._translation_actions.append(action)

    def _move_translation_slider(self, axis, step):
        slider = self.visualization_surface.transform_panel.translation_sliders[
            axis
        ]
        slider.setValue(slider.value() + step)

    def _initialize_application(self):
        self._initialization_worker = _ApplicationInitializer(self)
        self._initialization_worker.ready.connect(self._finish_initialization)
        self._initialization_worker.failed.connect(self._initialization_failed)
        self._initialization_worker.start()

    def _finish_initialization(
        self, loader_class, viewer_2d_class, viewer_3d_class, files
    ):
        try:
            self._loader_class = loader_class
            self.add_files_to_selector(files)
            self.viewer_2d = viewer_2d_class(self)
            self.viewer_3d = viewer_3d_class(self)
            if hasattr(self.viewer_3d, "visibility_stats_updated"):
                self.viewer_3d.visibility_stats_updated.connect(
                    self._on_visibility_stats_updated
                )
            if hasattr(self.viewer_3d, "vessel_picked"):
                self.viewer_3d.vessel_picked.connect(self._on_vessel_picked)
            if hasattr(self.viewer_3d, "light_offset_changed"):
                self.viewer_3d.light_offset_changed.connect(
                    self._sync_light_sliders
                )
            self.visualization_surface.set_viewers(
                self.viewer_2d, self.viewer_3d
            )
            self._update_antialiasing(
                self.antialiasing_checkbox.isChecked()
            )
            self._connect_transform_controls()
            self.visualization_surface.hide_loading()
            self.status_label.setText("Aplicação pronta para uso.")
            self._root_stack.setCurrentWidget(self._main_interface)
        except Exception as error:
            self._initialization_failed(str(error))

    def _initialization_failed(self, error):
        message = f"Não foi possível iniciar a aplicação.\n\nDetalhes: {error}"
        self._loading_screen.show_error(message)
        if self._initialization_worker.isRunning():
            self._initialization_worker.wait()
        QMessageBox.critical(self, "Falha na inicialização", message)
        self.close()

    def center_on_primary_screen(self):
        screen = QGuiApplication.primaryScreen()
        if screen is None:
            return

        available_geometry = screen.availableGeometry()
        frame_geometry = self.frameGeometry()
        frame_width = frame_geometry.width()
        frame_height = frame_geometry.height()

        if (
            frame_width > available_geometry.width()
            or frame_height > available_geometry.height()
        ):
            frame_margins_width = max(0, frame_width - self.width())
            frame_margins_height = max(0, frame_height - self.height())
            self.resize(
                max(1, available_geometry.width() - frame_margins_width),
                max(1, available_geometry.height() - frame_margins_height),
            )
            frame_geometry = self.frameGeometry()

        x = available_geometry.left() + (
            available_geometry.width() - frame_geometry.width()
        ) // 2
        y = available_geometry.top() + (
            available_geometry.height() - frame_geometry.height()
        ) // 2
        self.move(x, y)

    def browse_file(self):
        file_paths, _ = QFileDialog.getOpenFileNames(
            self,
            "Selecionar arquivos VTK",
            str(PROJECT_ROOT / "data"),
            "Arquivos VTK (*.vtk)",
        )
        if not file_paths:
            return

        added_files = self.add_files_to_selector(file_paths)
        self.status_label.setText(
            f"{len(added_files)} arquivo(s) adicionado(s) à lista."
            if added_files
            else "Os arquivos selecionados já estão na lista."
        )
        file_path = str(Path(file_paths[-1]).resolve())
        index = self.file_selector.findData(file_path)
        if index != -1:
            self.file_selector.setCurrentIndex(index)
            self.load_selected_model()

    def browse_directory(self):
        directory = QFileDialog.getExistingDirectory(
            self,
            "Selecionar pasta com arquivos VTK",
            str(PROJECT_ROOT / "data"),
        )
        if not directory:
            return

        files = sorted(
            Path(directory).glob("*.vtk"),
            key=lambda path: path.name.casefold(),
        )
        if not files:
            self.status_label.setText(
                "A pasta selecionada não contém arquivos .vtk."
            )
            return

        added_files = self.add_files_to_selector(files)
        self.status_label.setText(
            f"{len(added_files)} arquivo(s) adicionado(s) à lista."
            if added_files
            else "Os arquivos desta pasta já estão na lista."
        )

    def add_files_to_selector(self, file_paths):
        existing_paths = {
            str(Path(self.file_selector.itemData(index)).resolve()).casefold()
            for index in range(self.file_selector.count())
        }
        added_files = []
        for file_path in file_paths:
            path = Path(file_path).resolve()
            path_key = str(path).casefold()
            if path.suffix.casefold() != ".vtk" or path_key in existing_paths:
                continue
            self.file_selector.addItem(path.name, str(path))
            existing_paths.add(path_key)
            added_files.append(str(path))
        return added_files

    def load_selected_model(self):
        file_path = self.file_selector.currentData()
        if not file_path:
            self.status_label.setText("Selecione um modelo para carregar.")
            return
        if self._loader_class is None:
            self.status_label.setText(
                "Os visualizadores ainda estão sendo preparados."
            )
            return

        self._active_load_id += 1
        worker = _ModelLoadWorker(
            self._active_load_id,
            file_path,
            self._loader_class,
        )
        worker.model_loaded.connect(self._model_loaded)
        worker.model_failed.connect(self._model_load_failed)
        worker.finished.connect(
            lambda worker=worker: self._remove_model_worker(worker)
        )
        self._model_workers.append(worker)
        self.visualization_surface.show_loading("Carregando modelo...")
        self.status_label.setText("Carregando modelo...")
        worker.start()

    def _model_loaded(
        self,
        request_id,
        file_path,
        loader,
        model,
        statistics,
        radius_range,
        dimension,
    ):
        if request_id != self._active_load_id:
            return
        try:
            self.loader = loader
            self._current_dimension = dimension
            self._update_dimension_controls(dimension)
            color_map = self.color_map_selector.currentData()
            
            # Converte o range do slider (0-200) para a escala (0.0 - 2.0)
            thickness_scale = self.thickness_slider.value() / 100.0

            if dimension == 2:
                self.visualization_surface.viewer_container.setCurrentWidget(
                    self.viewer_2d
                )
                self.viewer_2d.show_model(model, color_map, thickness_scale=thickness_scale)
            else:
                self.visualization_surface.viewer_container.setCurrentWidget(
                    self.viewer_3d
                )
                self.viewer_3d.show_model(
                    model,
                    color_map,
                    thickness_scale=thickness_scale,
                )
                self.viewer_3d.set_camera_view("isometric")
                self.viewer_3d.set_parallel_projection(False)
            self.visualization_surface.transform_panel.reset_controls()
            for action in self._translation_actions:
                action.setEnabled(dimension == 3)
            self.visualization_surface.set_model_dimension(dimension)

            info = (
                f"Arquivo: {Path(file_path).name}\n\n"
                f"Pontos (vértices): {statistics['points']}\n"
                f"Segmentos: {statistics['segments']}\n\n"
                f"Atributos: {statistics['attributes']}"
            )
            if radius_range is not None:
                info += (
                    f"\n\nRaio mínimo: {radius_range['min']:.4f}"
                    f"\nRaio máximo: {radius_range['max']:.4f}"
                )
            self.info_label.setText(info)
            if dimension == 3 and hasattr(self, "metrics_label"):
                metrics = compute_vascular_metrics(model)
                self.metrics_label.setText(
                    f"Comprimento total: {metrics['total_length']:.4f}\n"
                    f"Volume estimado: {metrics['estimated_volume']:.4f}\n"
                    f"Bifurcações: {metrics['bifurcations']} | "
                    f"Terminais: {metrics['terminals']}"
                )
            self.status_label.setText("Modelo carregado com sucesso.")
        except Exception as error:
            self.status_label.setText(f"Erro ao exibir o modelo:\n{error}")
            self.info_label.setText(
                f"Erro ao carregar o modelo:\n{error}"
            )
        finally:
            self.visualization_surface.hide_loading()

    def _update_color_map(self):
        if self.loader is None or self._current_dimension is None:
            return

        model = self.loader.get_model()
        color_map = self.color_map_selector.currentData()
        thickness_scale = self.thickness_slider.value() / 100.0
        if self._current_dimension == 2:
            self.viewer_2d.show_model(model, color_map, thickness_scale=thickness_scale)
        else:
            self.viewer_3d.set_color_map(color_map)

    def _update_antialiasing(self, enabled):
        for viewer_name in ("viewer_2d", "viewer_3d"):
            viewer = getattr(self, viewer_name, None)
            if viewer is not None:
                viewer.set_antialiasing(enabled)

    def _model_load_failed(self, request_id, file_path, error):
        if request_id != self._active_load_id:
            return
        self.visualization_surface.hide_loading()
        message = f"Erro ao carregar o modelo:\n{error}"
        self.status_label.setText(message)
        self.info_label.setText(f"Arquivo: {Path(file_path).name}\n\n{message}")

    def _remove_model_worker(self, worker):
        if worker in self._model_workers:
            self._model_workers.remove(worker)
        worker.deleteLater()

    def _update_thickness_scale(self, value):
        thickness_scale = value / 100.0

        if self.loader is None:
            return

        if self._current_dimension == 2:
            model = self.loader.get_model()
            color_map = self.color_map_selector.currentData()

            if color_map is None:
                color_map = self.color_map_selector.currentText().lower()

            self.viewer_2d.show_model(
                model,
                color_map=color_map,
                thickness_scale=thickness_scale,
            )
        elif self._current_dimension == 3:
            self.viewer_3d.set_thickness_scale(thickness_scale)

    def _update_shading(self):
        if self.loader is None or self._current_dimension != 3:
            return

        shading = self.shading_selector.currentData()
        self.viewer_3d.set_shading(shading)

    def _add_3d_slider(
        self,
        parent_layout,
        title,
        minimum,
        maximum,
        initial,
        formatter,
        callback,
    ):
        row = QWidget()
        row_layout = QHBoxLayout(row)
        row_layout.setContentsMargins(0, 0, 0, 0)
        name_label = QLabel(title)
        value_label = QLabel(formatter(initial))
        value_label.setObjectName("statusLabel")
        row_layout.addWidget(name_label)
        row_layout.addStretch()
        row_layout.addWidget(value_label)

        slider = QSlider(Qt.Orientation.Horizontal)
        slider.setRange(minimum, maximum)
        slider.setValue(initial)
        slider.valueChanged.connect(
            lambda value: value_label.setText(formatter(value))
        )
        slider.valueChanged.connect(callback)

        parent_layout.addWidget(row)
        parent_layout.addWidget(slider)
        self._lighting_extra_widgets.extend([row, slider])
        return slider

    def _update_lighting(self, enabled):
        if self.loader is None or self._current_dimension != 3:
            return

        self.viewer_3d.set_lighting_enabled(enabled)

    def _update_light_type(self):
        if self.loader is None or self._current_dimension != 3:
            return
        self.viewer_3d.set_light_type(self.light_type_selector.currentData())

    def _update_light_marker(self, enabled):
        if self.loader is None or self._current_dimension != 3:
            return
        self.viewer_3d.set_show_light_marker(enabled)

    def _update_light_intensity(self, value):
        if self.loader is None or self._current_dimension != 3:
            return
        self.viewer_3d.set_light_intensity(value / 100.0)

    def _update_light_position(self, *_):
        if (
            getattr(self, "_syncing_light_sliders", False)
            or self.loader is None
            or self._current_dimension != 3
        ):
            return
        self.viewer_3d.set_light_position(
            self.light_x_slider.value() / 100.0,
            self.light_y_slider.value() / 100.0,
            self.light_z_slider.value() / 100.0,
        )

    def _sync_light_sliders(self, x, y, z):
        self._syncing_light_sliders = True
        try:
            for slider, value in (
                (self.light_x_slider, x),
                (self.light_y_slider, y),
                (self.light_z_slider, z),
            ):
                slider.setValue(int(round(value * 100)))
        finally:
            self._syncing_light_sliders = False

    def _update_material_properties(self, *_):
        if self.loader is None or self._current_dimension != 3:
            return
        self.viewer_3d.set_material_properties(
            diffuse=self.diffuse_slider.value() / 100.0,
            specular=self.specular_slider.value() / 100.0,
            specular_power=float(self.shininess_slider.value()),
        )

    def _update_backface_culling(self, enabled):
        if self.loader is None or self._current_dimension != 3:
            return
        self.viewer_3d.set_backface_culling(enabled)

    def _update_z_buffer(self, enabled):
        if self.loader is None or self._current_dimension != 3:
            return
        self.viewer_3d.set_z_buffer_enabled(enabled)

    def _update_painters(self, enabled):
        if self.loader is None or self._current_dimension != 3:
            return
        self.viewer_3d.set_painters_enabled(enabled)

    def _update_opacity(self, value):
        if self.loader is None or self._current_dimension != 3:
            return
        self.viewer_3d.set_opacity(value / 100.0)

    def _update_texture_target(self):
        if self.loader is None or self._current_dimension != 3:
            return
        self.viewer_3d.set_texture_target(self.texture_selector.currentData())

    def _update_bilinear_filtering(self, enabled):
        if self.loader is None or self._current_dimension != 3:
            return
        self.viewer_3d.set_bilinear_filtering(enabled)

    def _update_ray_casting(self, enabled):
        if self.loader is None or self._current_dimension != 3:
            return
        self.viewer_3d.set_ray_casting_enabled(enabled)

    def _clear_ray_picking(self):
        if self.loader is None or self._current_dimension != 3:
            return
        self.viewer_3d.clear_ray_picking()

    def _on_vessel_picked(self, hit):
        if not hasattr(self, "ray_casting_info_label"):
            return
        if not hit:
            self.ray_casting_info_label.setText("Nenhum vaso selecionado.")
            return
        self.ray_casting_info_label.setText(
            f"Vaso #{hit['cell_id']} | Raio: {hit['radius']:.4f} | "
            f"Compr.: {hit['length']:.4f} | t: {hit['t']:.4f}"
        )

    def _open_ray_tracing_demo(self):
        dialog = RayTracingDialog(self)
        dialog.exec()

    def _update_radius_filter(self, *_):
        if self.loader is None or self._current_dimension != 3:
            return
        self.viewer_3d.set_radius_filter(
            self.radius_min_slider.value() / 100.0,
            self.radius_max_slider.value() / 100.0,
        )

    def _update_major_vessels(self, enabled):
        if self.loader is None or self._current_dimension != 3:
            return
        self.viewer_3d.set_highlight_major_vessels(enabled)

    def _export_3d_screenshot(self):
        if self.loader is None or self._current_dimension != 3:
            return
        figures_dir = PROJECT_ROOT / "report" / "figures"
        figures_dir.mkdir(parents=True, exist_ok=True)
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "Exportar captura 3D",
            str(figures_dir / "captura_3d.png"),
            "Imagens PNG (*.png)",
        )
        if not file_path:
            return
        self.viewer_3d.export_screenshot(file_path)
        self.status_label.setText(f"Captura salva em: {Path(file_path).name}")

    def _on_visibility_stats_updated(self, stats):
        if not stats or not hasattr(self, "visibility_stats_label"):
            return
        self.visibility_stats_label.setText(
            f"Faces N·V > 0 (frontais): {stats['front_count']} / "
            f"{stats['total_faces']} (traseiras: {stats['back_count']})"
        )

    def _update_dimension_controls(self, dimension):
        is_3d = dimension == 3

        for section in getattr(self, "_3d_sections", ()):
            section.setVisible(is_3d)

        self.shading_title.setVisible(is_3d)
        self.shading_selector.setVisible(is_3d)

        self.lighting_title.setVisible(is_3d)
        self.lighting_checkbox.setVisible(is_3d)

        for widget in getattr(self, "_lighting_extra_widgets", ()):
            widget.setVisible(is_3d)

        for widget in getattr(self, "_extras_widgets", ()):
            widget.setVisible(is_3d)

        for widget_name in (
            "visibility_title",
            "backface_culling_checkbox",
            "z_buffer_checkbox",
            "painters_checkbox",
            "visibility_stats_label",
            "transparency_title",
            "opacity_presets_row",
            "texture_title",
            "texture_selector",
            "bilinear_checkbox",
            "ray_casting_title",
            "ray_casting_checkbox",
            "clear_ray_button",
            "ray_casting_info_label",
            "ray_tracing_title",
            "ray_tracing_button",
        ):
            widget = getattr(self, widget_name, None)
            if widget is not None:
                widget.setVisible(is_3d)
