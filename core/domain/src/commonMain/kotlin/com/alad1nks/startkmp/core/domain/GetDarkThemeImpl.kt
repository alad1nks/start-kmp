package com.alad1nks.startkmp.core.domain

import com.alad1nks.startkmp.core.data.repository.SettingsRepository
import kotlinx.coroutines.flow.Flow

internal class GetDarkThemeImpl(
    private val settingsRepository: SettingsRepository,
) : GetDarkTheme {
    override fun invoke(): Flow<Boolean?> {
        return settingsRepository.getDarkTheme()
    }
}
