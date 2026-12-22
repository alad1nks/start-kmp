package com.alad1nks.startkmp.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Info
import androidx.compose.material.icons.filled.Settings
import androidx.compose.material3.FilledTonalButton
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import com.alad1nks.startkmp.core.model.ThemeMode
import com.alad1nks.startkmp.feature.settings.SettingsState
import com.alad1nks.startkmp.navigation.Section
import com.alad1nks.startkmp.resources.Res
import com.alad1nks.startkmp.resources.about
import com.alad1nks.startkmp.resources.appString
import com.alad1nks.startkmp.resources.customize
import com.alad1nks.startkmp.resources.home
import com.alad1nks.startkmp.resources.theme
import com.alad1nks.startkmp.resources.theme_dark
import com.alad1nks.startkmp.resources.theme_light
import com.alad1nks.startkmp.resources.theme_system

@Composable
internal fun HomeScreen(state: SettingsState, openSettings: (Section) -> Unit) {
    val theme =
        when (state.themeMode) {
            ThemeMode.SYSTEM -> Res.string.theme_system
            ThemeMode.LIGHT -> Res.string.theme_light
            ThemeMode.DARK -> Res.string.theme_dark
        }
    Box(Modifier.fillMaxSize(), contentAlignment = Alignment.TopCenter) {
        Column(
            modifier =
                Modifier
                    .widthIn(max = 560.dp)
                    .fillMaxWidth()
                    .verticalScroll(rememberScrollState())
                    .padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(16.dp),
        ) {
            Text(
                text = appString(Res.string.home),
                style = MaterialTheme.typography.headlineLarge,
                modifier = Modifier.semantics { heading() },
            )
            Surface(
                shape = MaterialTheme.shapes.extraLarge,
                color = MaterialTheme.colorScheme.surfaceContainer,
                modifier = Modifier.fillMaxWidth(),
            ) {
                Column(Modifier.padding(24.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                    Text(appString(Res.string.theme), style = MaterialTheme.typography.labelLarge)
                    Text(appString(theme), style = MaterialTheme.typography.headlineMedium)
                    FilledTonalButton(onClick = { openSettings(Section.Appearance) }) {
                        Icon(Icons.Default.Settings, contentDescription = null, modifier = Modifier.size(18.dp))
                        Text(appString(Res.string.customize), Modifier.padding(start = 8.dp))
                    }
                }
            }
            TextButton(onClick = { openSettings(Section.About) }, modifier = Modifier.testTag("open-about")) {
                Icon(Icons.Default.Info, contentDescription = null, modifier = Modifier.size(18.dp))
                Text(appString(Res.string.about), Modifier.padding(start = 8.dp))
            }
        }
    }
}
