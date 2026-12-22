package com.alad1nks.startkmp.core.domain

import com.alad1nks.startkmp.core.data.repository.SettingsRepository
import com.alad1nks.startkmp.core.model.ThemeMode

internal class SetDarkThemeImpl(
    private val settingsRepository: SettingsRepository,
) : SetDarkTheme {
    override suspend fun invoke(value: ThemeMode) {
        settingsRepository.setDarkTheme(value)
    }
}
