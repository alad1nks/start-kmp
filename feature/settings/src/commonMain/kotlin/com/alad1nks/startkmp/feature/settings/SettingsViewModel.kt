package com.alad1nks.startkmp.feature.settings

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.alad1nks.startkmp.core.domain.GetDarkTheme
import com.alad1nks.startkmp.core.domain.GetLanguage
import com.alad1nks.startkmp.core.domain.SetDarkTheme
import com.alad1nks.startkmp.core.domain.SetLanguage
import com.alad1nks.startkmp.core.model.Language
import com.alad1nks.startkmp.core.model.ThemeMode
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.launch
import org.koin.core.module.dsl.viewModel
import org.koin.dsl.module

val SettingsModule =
    module {
        viewModel { SettingsViewModel(get(), get(), get(), get()) }
    }

data class SettingsState(
    val themeMode: ThemeMode = ThemeMode.SYSTEM,
    val language: Language = Language.SYSTEM,
    val saveFailed: Boolean = false,
)

class SettingsViewModel(
    getDarkTheme: GetDarkTheme,
    getLanguage: GetLanguage,
    private val setDarkTheme: SetDarkTheme,
    private val setLanguage: SetLanguage,
) : ViewModel() {
    private val saveFailed = MutableStateFlow(false)
    val state = combine(getDarkTheme(), getLanguage(), saveFailed, ::SettingsState).distinctUntilChanged()

    fun selectTheme(mode: ThemeMode) {
        save { setDarkTheme(mode) }
    }

    fun selectLanguage(language: Language) {
        save { setLanguage(language) }
    }

    private fun save(write: suspend () -> Unit) {
        viewModelScope.launch {
            try {
                write()
                saveFailed.value = false
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (_: Exception) {
                // Keep displaying the last confirmed settings. A new selection retries the write.
                saveFailed.value = true
            }
        }
    }
}
