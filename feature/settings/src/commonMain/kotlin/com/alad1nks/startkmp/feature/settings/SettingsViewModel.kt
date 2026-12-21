package com.alad1nks.startkmp.feature.settings

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.alad1nks.startkmp.core.domain.GetDarkTheme
import com.alad1nks.startkmp.core.domain.GetLanguage
import com.alad1nks.startkmp.core.domain.SetDarkTheme
import com.alad1nks.startkmp.core.domain.SetLanguage
import com.alad1nks.startkmp.core.model.Language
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
    val darkTheme: Boolean? = null,
    val language: Language = Language.SYSTEM,
)

class SettingsViewModel(
    getDarkTheme: GetDarkTheme,
    getLanguage: GetLanguage,
    private val setDarkTheme: SetDarkTheme,
    private val setLanguage: SetLanguage,
) : ViewModel() {
    val state = combine(getDarkTheme(), getLanguage(), ::SettingsState).distinctUntilChanged()

    fun selectTheme(dark: Boolean?) {
        viewModelScope.launch { setDarkTheme(dark) }
    }

    fun selectLanguage(language: Language) {
        viewModelScope.launch { setLanguage(language) }
    }
}
