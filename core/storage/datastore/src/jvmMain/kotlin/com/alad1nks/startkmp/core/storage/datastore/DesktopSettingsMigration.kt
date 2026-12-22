package com.alad1nks.startkmp.core.storage.datastore

import androidx.datastore.core.DataMigration
import androidx.datastore.preferences.core.Preferences
import androidx.datastore.preferences.core.PreferencesFileSerializer
import androidx.datastore.preferences.core.booleanPreferencesKey
import androidx.datastore.preferences.core.stringPreferencesKey
import com.alad1nks.startkmp.core.model.Language
import com.alad1nks.startkmp.core.storage.common.SettingsKeys
import java.io.File
import java.io.IOException
import java.nio.file.Files
import java.nio.file.LinkOption.NOFOLLOW_LINKS

internal class DesktopSettingsMigration(
    private val legacy: File,
    private val target: File,
) : DataMigration<Preferences> {
    // Even an empty durable file can represent an intentional reset to system defaults.
    override suspend fun shouldMigrate(currentData: Preferences): Boolean =
        currentData.asMap().isEmpty() && Files.notExists(target.toPath(), NOFOLLOW_LINKS)

    override suspend fun migrate(currentData: Preferences): Preferences {
        val old =
            try {
                val path = legacy.toPath()
                if (!Files.isRegularFile(path, NOFOLLOW_LINKS) || Files.size(path) > 64 * 1024) return currentData
                val home = File(System.getProperty("user.home")).toPath()
                if (Files.getOwner(path, NOFOLLOW_LINKS) != Files.getOwner(home)) {
                    return currentData
                }
                Files.newInputStream(path, NOFOLLOW_LINKS).use { PreferencesFileSerializer.readFrom(it) }
            } catch (_: IOException) {
                return currentData
            } catch (_: SecurityException) {
                return currentData
            }

        val theme = booleanPreferencesKey(SettingsKeys.DARK_THEME)
        val language = stringPreferencesKey(SettingsKeys.LANGUAGE)
        val result = currentData.toMutablePreferences()
        (old.asMap()[theme] as? Boolean)?.let { result[theme] = it }
        val code = old.asMap()[language] as? String
        if (code != null && (code == "system" || Language.entries.any { it.code == code })) {
            result[language] = code
        }
        return result.toPreferences()
    }

    // The old file may still be in use by an earlier release.
    override suspend fun cleanUp() = Unit
}
