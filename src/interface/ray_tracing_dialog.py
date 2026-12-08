"""Diálogo interativo para comparação entre Ray Casting e Ray Tracing."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
)

from visualization.ray_tracer import render_ray_traced_image


def _numpy_rgb_to_pixmap(rgb_array) -> QPixmap:
    height, width, _ = rgb_array.shape
    contiguous = rgb_array if rgb_array.flags["C_CONTIGUOUS"] else rgb_array.copy()
    qimg = QImage(
        contiguous.data,
        width,
        height,
        3 * width,
        QImage.Format.Format_RGB888,
    )
    return QPixmap.fromImage(qimg.copy())


class RayTracingDialog(QDialog):
    """Janela integrada para demonstrar Ray Casting vs. Ray Tracing recursivo."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Módulo 7 - Introdução ao Ray Tracing")
        self.resize(820, 520)

        layout = QVBoxLayout(self)

        controls = QHBoxLayout()
        controls.addWidget(QLabel("Modo:"))
        self.mode_combo = QComboBox()
        self.mode_combo.addItem("Comparar (Ray Casting vs Ray Tracing)", "compare")
        self.mode_combo.addItem("Ray Tracing (Sombras + Reflexões)", "ray_tracing")
        self.mode_combo.addItem("Ray Casting (Apenas raios primários)", "ray_casting")
        controls.addWidget(self.mode_combo)

        self.shadows_checkbox = QCheckBox("Sombras")
        self.shadows_checkbox.setChecked(True)
        controls.addWidget(self.shadows_checkbox)

        self.reflections_checkbox = QCheckBox("Reflexões")
        self.reflections_checkbox.setChecked(True)
        controls.addWidget(self.reflections_checkbox)

        controls.addWidget(QLabel("Profundidade:"))
        self.depth_spin = QSpinBox()
        self.depth_spin.setRange(0, 3)
        self.depth_spin.setValue(2)
        controls.addWidget(self.depth_spin)

        controls.addWidget(QLabel("Resolução:"))
        self.resolution_combo = QComboBox()
        self.resolution_combo.addItem("Rápida (140x100)", (140, 100))
        self.resolution_combo.addItem("Média (220x160)", (220, 160))
        self.resolution_combo.addItem("Alta (320x220)", (320, 220))
        controls.addWidget(self.resolution_combo)

        self.render_button = QPushButton("Renderizar cena")
        self.render_button.clicked.connect(self.render_scene)
        controls.addWidget(self.render_button)
        layout.addLayout(controls)

        images_row = QHBoxLayout()
        self.left_label = QLabel()
        self.left_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.left_label.setMinimumSize(320, 240)
        self.right_label = QLabel()
        self.right_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.right_label.setMinimumSize(320, 240)
        images_row.addWidget(self.left_label)
        images_row.addWidget(self.right_label)
        layout.addLayout(images_row, stretch=1)

        self.stats_label = QLabel("")
        self.stats_label.setWordWrap(True)
        layout.addWidget(self.stats_label)

        self.render_scene()

    def render_scene(self):
        mode = self.mode_combo.currentData()
        shadows = self.shadows_checkbox.isChecked()
        reflections = self.reflections_checkbox.isChecked()
        depth = self.depth_spin.value()
        width, height = self.resolution_combo.currentData()

        if mode == "compare":
            self.right_label.show()
            img_rc, stats_rc = render_ray_traced_image(
                width=width,
                height=height,
                mode="ray_casting",
            )
            img_rt, stats_rt = render_ray_traced_image(
                width=width,
                height=height,
                mode="ray_tracing",
                max_depth=depth,
                enable_shadows=shadows,
                enable_reflections=reflections,
            )
            self.left_label.setPixmap(
                _numpy_rgb_to_pixmap(img_rc).scaled(
                    380,
                    280,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )
            self.right_label.setPixmap(
                _numpy_rgb_to_pixmap(img_rt).scaled(
                    380,
                    280,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )
            self.stats_label.setText(
                f"Esquerda (Ray Casting): {stats_rc['total_rays']} raios "
                f"({stats_rc['elapsed_ms']:.0f} ms) | "
                f"Direita (Ray Tracing): {stats_rt['total_rays']} raios "
                f"(primários: {stats_rt['primary_rays']}, sombras: {stats_rt['shadow_rays']}, "
                f"reflexões: {stats_rt['reflection_rays']}, {stats_rt['elapsed_ms']:.0f} ms)"
            )
        else:
            self.right_label.hide()
            img, stats = render_ray_traced_image(
                width=int(width * 1.4),
                height=int(height * 1.4),
                mode=mode,
                max_depth=depth,
                enable_shadows=shadows,
                enable_reflections=reflections,
            )
            self.left_label.setPixmap(
                _numpy_rgb_to_pixmap(img).scaled(
                    640,
                    360,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )
            self.stats_label.setText(
                f"Raios totais: {stats['total_rays']} | Primários: {stats['primary_rays']} | "
                f"Sombras: {stats['shadow_rays']} | Reflexões: {stats['reflection_rays']} | "
                f"Tempo: {stats['elapsed_ms']:.0f} ms"
            )
