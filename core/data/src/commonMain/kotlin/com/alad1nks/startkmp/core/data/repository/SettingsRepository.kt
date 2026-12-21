package com.alad1nks.startkmp.core.data.repository

import com.alad1nks.startkmp.core.model.Language
import com.alad1nks.startkmp.core.model.ThemeMode
import com.alad1nks.startkmp.core.storage.common.Storage
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.map

class SettingsRepository(
    private val storage: Storage,
) {
    fun getDarkTheme(): Flow<ThemeMode> {
        return storage.getDarkTheme().map(ThemeMode::fromDarkTheme)
    }

    fun getLanguage(): Flow<Language> {
        return storage.getLanguageCode().map { languageCode ->
            Language.entries.firstOrNull {
                it.code == languageCode
            } ?: Language.SYSTEM
        }
    }

    suspend fun setDarkTheme(value: ThemeMode) {
        storage.setDarkTheme(value.darkTheme)
    }

    suspend fun setLanguage(value: Language) {
        val languageCode = value.code ?: "system"

        storage.setLanguageCode(languageCode)
    }
}
