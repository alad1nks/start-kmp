package com.alad1nks.startkmp.feature.settings

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.selection.selectableGroup
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.RadioButton
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import com.alad1nks.startkmp.core.model.Language
import com.alad1nks.startkmp.core.model.ThemeMode
import com.alad1nks.startkmp.resources.Res
import com.alad1nks.startkmp.resources.about
import com.alad1nks.startkmp.resources.appString
import com.alad1nks.startkmp.resources.appearance
import com.alad1nks.startkmp.resources.language
import com.alad1nks.startkmp.resources.language_en
import com.alad1nks.startkmp.resources.language_kk
import com.alad1nks.startkmp.resources.language_ru
import com.alad1nks.startkmp.resources.language_system
import com.alad1nks.startkmp.resources.platform
import com.alad1nks.startkmp.resources.settings
import com.alad1nks.startkmp.resources.settings_save_failed
import com.alad1nks.startkmp.resources.theme
import com.alad1nks.startkmp.resources.version

@Composable
fun SettingsScreen(
    state: SettingsState,
    version: String,
    platform: String,
    onThemeSelected: (ThemeMode) -> Unit,
    onLanguageSelected: (Language) -> Unit,
    startAtAbout: Boolean = false,
) {
    Surface(Modifier.fillMaxSize()) {
        BoxWithConstraints(
            modifier = Modifier.safeDrawingPadding(),
            contentAlignment = Alignment.TopCenter,
        ) {
            val wide = maxWidth >= 760.dp * LocalDensity.current.fontScale.coerceAtLeast(1f)
            Column(
                modifier =
                    Modifier
                        .widthIn(max = if (wide) 960.dp else 560.dp)
                        .fillMaxWidth()
                        .verticalScroll(rememberScrollState(initial = if (startAtAbout) Int.MAX_VALUE else 0))
                        .padding(if (wide) 32.dp else 16.dp),
                verticalArrangement = Arrangement.spacedBy(if (wide) 24.dp else 16.dp),
            ) {
                Text(
                    text = appString(Res.string.settings),
                    style = MaterialTheme.typography.headlineLarge,
                    modifier = Modifier.semantics { heading() },
                )
                if (state.saveFailed) {
                    Text(appString(Res.string.settings_save_failed), color = MaterialTheme.colorScheme.error)
                }
                if (wide) {
                    Row(horizontalArrangement = Arrangement.spacedBy(28.dp)) {
                        Appearance(state, onThemeSelected, onLanguageSelected, Modifier.weight(1.35f))
                        About(version, platform, Modifier.weight(1f))
                    }
                } else {
                    Appearance(state, onThemeSelected, onLanguageSelected)
                    About(version, platform)
                }
            }
        }
    }
}

@Composable
private fun Appearance(
    state: SettingsState,
    onThemeSelected: (ThemeMode) -> Unit,
    onLanguageSelected: (Language) -> Unit,
    modifier: Modifier = Modifier,
) {
    Column(modifier, verticalArrangement = Arrangement.spacedBy(8.dp)) {
        SectionTitle(appString(Res.string.appearance))
        Surface(shape = MaterialTheme.shapes.extraLarge, color = MaterialTheme.colorScheme.surfaceContainer) {
            Column(Modifier.padding(vertical = 12.dp)) {
                Label(appString(Res.string.theme))
                ThemePicker(state.themeMode, onThemeSelected)
                Label(appString(Res.string.language))
                Column(Modifier.selectableGroup()) {
                    for ((language, label) in listOf(
                        Language.SYSTEM to Res.string.language_system,
                        Language.ENGLISH to Res.string.language_en,
                        Language.RUSSIAN to Res.string.language_ru,
                        Language.KAZAKH to Res.string.language_kk,
                    )) {
                        val selected = language == state.language
                        Row(
                            modifier =
                                Modifier
                                    .fillMaxWidth()
                                    .heightIn(min = 48.dp)
                                    .selectable(selected, role = Role.RadioButton) { onLanguageSelected(language) }
                                    .padding(horizontal = 20.dp, vertical = 8.dp),
                            verticalAlignment = Alignment.CenterVertically,
                        ) {
                            Text(appString(label), Modifier.weight(1f))
                            RadioButton(selected, onClick = null)
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun SectionTitle(title: String) {
    Text(
        title,
        modifier = Modifier.semantics { heading() },
        style = MaterialTheme.typography.titleMedium,
        color = MaterialTheme.colorScheme.primary,
    )
}

@Composable
private fun Label(text: String) {
    Text(
        text,
        modifier = Modifier.padding(horizontal = 20.dp, vertical = 4.dp).semantics { heading() },
        style = MaterialTheme.typography.labelLarge,
        color = MaterialTheme.colorScheme.onSurfaceVariant,
    )
}

@Composable
private fun About(version: String, platform: String, modifier: Modifier = Modifier) {
    Column(modifier, verticalArrangement = Arrangement.spacedBy(8.dp)) {
        SectionTitle(appString(Res.string.about))
        Surface(shape = MaterialTheme.shapes.extraLarge, color = MaterialTheme.colorScheme.surfaceContainer) {
            Column(Modifier.padding(horizontal = 20.dp)) {
                Detail(appString(Res.string.version), version)
                HorizontalDivider()
                Detail(appString(Res.string.platform), platform)
            }
        }
    }
}

@Composable
private fun Detail(label: String, value: String) {
    Row(
        modifier = Modifier.fillMaxWidth().semantics(mergeDescendants = true) {}.padding(vertical = 12.dp),
        horizontalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        Text(label, Modifier.weight(1f))
        Text(
            text = value,
            modifier = Modifier.weight(1.2f),
            color = MaterialTheme.colorScheme.onSurfaceVariant,
            textAlign = TextAlign.End,
        )
    }
}
