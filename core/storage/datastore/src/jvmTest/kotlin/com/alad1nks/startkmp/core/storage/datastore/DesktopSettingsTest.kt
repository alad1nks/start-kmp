package com.alad1nks.startkmp.core.storage.datastore

import androidx.datastore.core.DataStore
import androidx.datastore.preferences.core.PreferenceDataStoreFactory
import androidx.datastore.preferences.core.Preferences
import androidx.datastore.preferences.core.PreferencesFileSerializer
import androidx.datastore.preferences.core.booleanPreferencesKey
import androidx.datastore.preferences.core.preferencesOf
import androidx.datastore.preferences.core.stringPreferencesKey
import com.alad1nks.startkmp.core.model.Language
import com.alad1nks.startkmp.core.storage.common.SettingsKeys
import com.alad1nks.startkmp.core.storage.datastore.di.resetCorruptPreferences
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.cancelAndJoin
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.flow
import kotlinx.coroutines.flow.take
import kotlinx.coroutines.flow.toList
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import java.io.File
import java.io.IOException
import java.nio.file.Files
import kotlin.io.path.createTempDirectory
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertNull
import kotlin.test.assertTrue

class DesktopSettingsTest {
    private val theme = booleanPreferencesKey(SettingsKeys.DARK_THEME)
    private val language = stringPreferencesKey(SettingsKeys.LANGUAGE)
    private val code = Language.entries.firstNotNullOf { it.code }

    @Test
    fun usesPerUserDirectories() {
        val home = File("/home/user")
        val app = "com.alad1nks.startkmp/$STORAGE_DATA_STORE_FILE_NAME"
        assertEquals(home.resolve(".config/$app"), desktopSettingsFile(home, "Linux") { "relative" })
        assertEquals(home.resolve("config/$app"), desktopSettingsFile(home, "Linux") { "/home/user/config" })
        assertEquals(home.resolve("Library/Application Support/$app"), desktopSettingsFile(home, "Mac OS X"))
        assertEquals(home.resolve("AppData/Roaming/$app"), desktopSettingsFile(home, "Windows 11") { null })
    }

    @Test
    fun migratesOnlyKnownSettingsAndDoesNotRestoreOverReset() =
        withFiles { legacy, target ->
            val extra = stringPreferencesKey("other")
            legacy.writePreferences(preferencesOf(theme to false, language to code, extra to "discard"))
            session(legacy, target) { prefs ->
                assertEquals(false, prefs.getBoolean(theme.name).first())
                assertEquals(code, prefs.getString(language.name).first())
                assertNull(prefs.getString(extra.name).first())
                prefs.setBoolean(theme.name, null)
                prefs.setString(language.name, "system")
            }
            assertTrue(legacy.isFile)
            session(legacy, target) { prefs ->
                assertNull(prefs.getBoolean(theme.name).first())
                assertEquals("system", prefs.getString(language.name).first())
            }
            target.writeBytes(byteArrayOf())
            session(legacy, target) { prefs -> assertNull(prefs.getBoolean(theme.name).first()) }
        }

    @Test
    fun skipsInvalidValuesWithoutLosingValidOnes() =
        withFiles { legacy, target ->
            legacy.writePreferences(preferencesOf(theme to true, language to "unsupported"))
            session(legacy, target) { prefs ->
                assertNull(prefs.getString(language.name).first())
                assertEquals(true, prefs.getBoolean(theme.name).first())
            }
            target.writePreferences(preferencesOf(stringPreferencesKey(theme.name) to "true", language to code))
            session(legacy, target) { prefs ->
                assertNull(prefs.getBoolean(theme.name).first())
                assertEquals(code, prefs.getString(language.name).first())
                prefs.setBoolean(theme.name, false)
                assertEquals(false, prefs.getBoolean(theme.name).first())
            }
        }

    @Test
    fun ignoresCorruptLegacyAndRecoversCorruptDestination() =
        withFiles { legacy, target ->
            legacy.writeText("broken")
            session(legacy, target) { prefs ->
                assertNull(prefs.getBoolean(theme.name).first())
                prefs.setBoolean(theme.name, true)
            }
            legacy.writePreferences(preferencesOf(theme to true))
            target.writeText("broken")
            session(legacy, target) { prefs ->
                assertNull(prefs.getBoolean(theme.name).first())
                prefs.setBoolean(theme.name, false)
            }
            session(legacy, target) { prefs -> assertEquals(false, prefs.getBoolean(theme.name).first()) }
        }

    @Test
    fun ignoresLegacySymlink() =
        withFiles { legacy, target ->
            val other = legacy.resolveSibling("other")
            other.writePreferences(preferencesOf(theme to true))
            Files.createSymbolicLink(legacy.toPath(), other.toPath())
            session(legacy, target) { prefs -> assertNull(prefs.getBoolean(theme.name).first()) }
        }

    @Test
    fun retriesFailedReadsAndKeepsLastKnownValue() =
        runBlocking {
            var attempts = 0
            val store =
                object : DataStore<Preferences> {
                    override val data =
                        flow {
                            attempts++
                            if (attempts == 1) throw IOException()
                            emit(preferencesOf(theme to (attempts == 2)))
                            if (attempts == 2) throw IOException()
                        }

                    override suspend fun updateData(transform: suspend (Preferences) -> Preferences): Preferences =
                        error("Read only")
                }
            val values = withTimeout(5_000) { AppPreferencesImpl(store).getBoolean(theme.name).take(3).toList() }
            assertEquals(listOf(null, true, false), values)
        }

    private suspend fun File.writePreferences(data: Preferences) {
        outputStream().use { PreferencesFileSerializer.writeTo(data, it) }
    }

    private fun withFiles(block: suspend (File, File) -> Unit) {
        val dir = createTempDirectory().toFile()
        try {
            runBlocking {
                withTimeout(5_000) {
                    block(dir.resolve("old.preferences_pb"), dir.resolve("new/settings.preferences_pb"))
                }
            }
        } finally {
            dir.deleteRecursively()
        }
    }

    private suspend fun session(legacy: File, target: File, block: suspend (AppPreferencesImpl) -> Unit) {
        val job = Job()
        val store =
            PreferenceDataStoreFactory.create(
                corruptionHandler = resetCorruptPreferences,
                migrations = listOf(DesktopSettingsMigration(legacy, target)),
                scope = CoroutineScope(job + Dispatchers.IO),
            ) { target }
        try {
            block(AppPreferencesImpl(store))
        } finally {
            job.cancelAndJoin()
        }
    }
}
