package com.alad1nks.startkmp.ui

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.ui.platform.LocalLocale
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.alad1nks.startkmp.core.model.Language
import com.alad1nks.startkmp.core.model.ThemeMode
import com.alad1nks.startkmp.di.CommonModules
import com.alad1nks.startkmp.di.PlatformModules
import com.alad1nks.startkmp.feature.designsystem.theme.AppTheme
import com.alad1nks.startkmp.feature.settings.SettingsScreen
import com.alad1nks.startkmp.feature.settings.SettingsState
import com.alad1nks.startkmp.feature.settings.SettingsViewModel
import com.alad1nks.startkmp.getPlatform
import com.alad1nks.startkmp.navigation.Navigator
import com.alad1nks.startkmp.navigation.Section
import com.alad1nks.startkmp.navigation.rememberNavigator
import com.alad1nks.startkmp.resources.LocalAppLanguage
import org.koin.compose.KoinApplication
import org.koin.compose.viewmodel.koinViewModel
import org.koin.dsl.koinConfiguration

@Composable
fun App(version: String = "1.0.0", navigator: Navigator = rememberNavigator()) {
    KoinApplication(
        configuration = koinConfiguration { modules(CommonModules + PlatformModules) },
    ) {
        val viewModel = koinViewModel<SettingsViewModel>()
        val state by viewModel.state.collectAsStateWithLifecycle(initialValue = SettingsState())
        AppContent(
            navigator = navigator,
            state = state,
            version = version,
            platform = remember { getPlatform().name },
            onThemeSelected = viewModel::selectTheme,
            onLanguageSelected = viewModel::selectLanguage,
        )
    }
}

@Composable
internal fun AppContent(
    state: SettingsState,
    version: String,
    platform: String,
    onThemeSelected: (ThemeMode) -> Unit,
    onLanguageSelected: (Language) -> Unit,
    systemDark: Boolean = isSystemInDarkTheme(),
    systemLanguage: String = LocalLocale.current.language,
    navigator: Navigator = rememberNavigator(),
) {
    AppTheme(darkTheme = state.themeMode.darkTheme ?: systemDark) {
        CompositionLocalProvider(LocalAppLanguage provides (state.language.code ?: systemLanguage)) {
            NavigationShell(navigator, state) { section ->
                SettingsScreen(
                    state = state,
                    version = version,
                    platform = platform,
                    onThemeSelected = onThemeSelected,
                    onLanguageSelected = onLanguageSelected,
                    startAtAbout = section == Section.About,
                )
            }
        }
    }
}
