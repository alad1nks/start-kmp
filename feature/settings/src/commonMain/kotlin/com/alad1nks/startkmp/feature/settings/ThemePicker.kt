package com.alad1nks.startkmp.feature.settings

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.selection.selectableGroup
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.drawscope.clipRect
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import com.alad1nks.startkmp.core.model.ThemeMode
import com.alad1nks.startkmp.feature.designsystem.theme.onPrimaryContainerLight
import com.alad1nks.startkmp.feature.designsystem.theme.primaryContainerLight
import com.alad1nks.startkmp.feature.designsystem.theme.primaryDark
import com.alad1nks.startkmp.feature.designsystem.theme.primaryLight
import com.alad1nks.startkmp.feature.designsystem.theme.surfaceDark
import com.alad1nks.startkmp.feature.designsystem.theme.surfaceLight
import com.alad1nks.startkmp.feature.designsystem.theme.tertiaryContainerDark
import com.alad1nks.startkmp.feature.designsystem.theme.tertiaryContainerLight
import com.alad1nks.startkmp.resources.Res
import com.alad1nks.startkmp.resources.appString
import com.alad1nks.startkmp.resources.theme_dark
import com.alad1nks.startkmp.resources.theme_light
import com.alad1nks.startkmp.resources.theme_system

@Composable
internal fun ThemePicker(current: ThemeMode, onSelect: (ThemeMode) -> Unit) {
    val choices =
        listOf(
            ThemeMode.SYSTEM to Res.string.theme_system,
            ThemeMode.LIGHT to Res.string.theme_light,
            ThemeMode.DARK to Res.string.theme_dark,
        )
    BoxWithConstraints(Modifier.fillMaxWidth().padding(12.dp).selectableGroup()) {
        val spacing = Arrangement.spacedBy(8.dp)
        if (maxWidth >= 296.dp * LocalDensity.current.fontScale) {
            Row(horizontalArrangement = spacing) {
                for ((mode, label) in choices) {
                    ThemeOption(mode, appString(label), mode == current, Modifier.weight(1f)) { onSelect(mode) }
                }
            }
        } else {
            Column(verticalArrangement = spacing) {
                for ((mode, label) in choices) {
                    ThemeOption(mode, appString(label), mode == current, Modifier.fillMaxWidth(), compact = true) {
                        onSelect(mode)
                    }
                }
            }
        }
    }
}

@Composable
private fun ThemeOption(
    mode: ThemeMode,
    label: String,
    selected: Boolean,
    modifier: Modifier,
    compact: Boolean = false,
    onClick: () -> Unit,
) {
    val colors = MaterialTheme.colorScheme
    val shape = MaterialTheme.shapes.large
    val option =
        modifier
            .clip(shape)
            .background(if (selected) colors.primaryContainer else colors.surface)
            .border(if (selected) 2.dp else 1.dp, if (selected) colors.primary else colors.outlineVariant, shape)
            .selectable(selected, role = Role.RadioButton, onClick = onClick)
            .heightIn(min = 48.dp)
            .padding(6.dp)
    val color = if (selected) colors.onPrimaryContainer else colors.onSurface
    if (compact) {
        Row(
            option,
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            Landscape(mode, Modifier.width(56.dp))
            Text(label, color = color)
        }
    } else {
        Column(
            option,
            horizontalAlignment = Alignment.CenterHorizontally,
            verticalArrangement = Arrangement.spacedBy(6.dp),
        ) {
            Landscape(mode, Modifier.fillMaxWidth())
            Text(label, color = color, style = MaterialTheme.typography.labelMedium, textAlign = TextAlign.Center)
        }
    }
}

@Composable
private fun Landscape(mode: ThemeMode, modifier: Modifier) {
    Canvas(modifier.height(40.dp).clip(MaterialTheme.shapes.medium)) {
        if (mode == ThemeMode.SYSTEM) {
            clipRect(right = center.x) { drawLandscape(false) }
            clipRect(left = center.x) { drawLandscape(true) }
        } else {
            drawLandscape(mode == ThemeMode.DARK)
        }
    }
}

private fun DrawScope.drawLandscape(night: Boolean) {
    val sky = if (night) surfaceDark else tertiaryContainerLight
    val radius = size.height * 0.16f
    val orb = Offset(size.width * (if (night) 0.74f else 0.26f), size.height * 0.32f)
    drawRect(sky)
    drawCircle(if (night) primaryDark else surfaceLight, radius, orb)
    if (night) drawCircle(sky, radius, orb + Offset(radius * 0.55f, -radius * 0.3f))
    drawOval(
        if (night) tertiaryContainerDark else primaryContainerLight,
        Offset(size.width * 0.18f, size.height * 0.48f),
        Size(size.width * 1.2f, size.height),
    )
    drawOval(
        if (night) onPrimaryContainerLight else primaryLight,
        Offset(-center.x, size.height * 0.61f),
        Size(size.width * 1.4f, size.height),
    )
}
