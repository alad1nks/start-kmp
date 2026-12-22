package com.alad1nks.startkmp.core.domain

import com.alad1nks.startkmp.core.data.repository.SettingsRepository
import com.alad1nks.startkmp.core.model.ThemeMode
import kotlinx.coroutines.flow.Flow

internal class GetDarkThemeImpl(
    private val settingsRepository: SettingsRepository,
) : GetDarkTheme {
    override fun invoke(): Flow<ThemeMode> {
        return settingsRepository.getDarkTheme()
    }
}
