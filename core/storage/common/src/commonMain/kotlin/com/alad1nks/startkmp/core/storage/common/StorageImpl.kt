package com.alad1nks.startkmp.core.storage.common

import kotlinx.coroutines.flow.Flow

internal class StorageImpl(
    private val appPreferences: AppPreferences,
) : Storage {
    override fun getDarkTheme(): Flow<Boolean?> {
        return appPreferences.getBoolean(SettingsKeys.DARK_THEME)
    }

    override fun getLanguageCode(): Flow<String?> {
        return appPreferences.getString(SettingsKeys.LANGUAGE)
    }

    override suspend fun setDarkTheme(value: Boolean?) {
        appPreferences.setBoolean(SettingsKeys.DARK_THEME, value)
    }

    override suspend fun setLanguageCode(value: String) {
        appPreferences.setString(SettingsKeys.LANGUAGE, value)
    }
}

object SettingsKeys {
    const val DARK_THEME = "dark_theme"
    const val LANGUAGE = "language"
}
