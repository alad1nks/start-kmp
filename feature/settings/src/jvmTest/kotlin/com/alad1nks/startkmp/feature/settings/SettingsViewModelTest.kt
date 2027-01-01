package com.alad1nks.startkmp.feature.settings

import androidx.datastore.preferences.core.PreferenceDataStoreFactory
import com.alad1nks.startkmp.core.data.di.DataModule
import com.alad1nks.startkmp.core.domain.di.DomainModule
import com.alad1nks.startkmp.core.model.Language
import com.alad1nks.startkmp.core.model.ThemeMode
import com.alad1nks.startkmp.core.storage.common.AppPreferences
import com.alad1nks.startkmp.core.storage.common.di.StorageCommonModule
import com.alad1nks.startkmp.core.storage.datastore.di.StorageDataStoreModule
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.cancelAndJoin
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import org.koin.dsl.koinApplication
import org.koin.dsl.module
import java.io.File
import kotlin.io.path.createTempDirectory
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertNull

// Raw stored keys, declared once to keep the lines that use them short.
private const val DARK_THEME = "dark_theme"
private const val LANGUAGE = "language"

class SettingsViewModelTest {
    @Test
    fun restoresChoicesAndReturnsToSystem() =
        withPreferences { file ->
            session(file) { model, _ ->
                assertEquals(SettingsState(), model.state.first())
                model.selectTheme(ThemeMode.LIGHT)
                model.selectLanguage(Language.RUSSIAN)
                model.await(SettingsState(ThemeMode.LIGHT, Language.RUSSIAN))
            }
            session(file) { model, _ ->
                assertEquals(SettingsState(ThemeMode.LIGHT, Language.RUSSIAN), model.state.first())
                model.selectTheme(ThemeMode.DARK)
                model.selectLanguage(Language.KAZAKH)
                model.await(SettingsState(ThemeMode.DARK, Language.KAZAKH))
            }
            session(file) { model, preferences ->
                assertEquals(SettingsState(ThemeMode.DARK, Language.KAZAKH), model.state.first())
                model.selectLanguage(Language.ENGLISH)
                model.await(SettingsState(ThemeMode.DARK, Language.ENGLISH))
                model.selectTheme(ThemeMode.SYSTEM)
                model.selectLanguage(Language.SYSTEM)
                model.await(SettingsState())
                assertNull(preferences.getBoolean(DARK_THEME).first())
                assertEquals("system", preferences.getString(LANGUAGE).first())
            }
            session(file) { model, _ ->
                assertEquals(SettingsState(), model.state.first())
            }
        }

    @Test
    fun readsExistingKeysAndFallsBackForUnknownLanguage() =
        withPreferences { file ->
            session(file) { model, preferences ->
                preferences.setBoolean(DARK_THEME, false)
                preferences.setString(LANGUAGE, "ru")
                assertEquals(SettingsState(ThemeMode.LIGHT, Language.RUSSIAN), model.state.first())
                preferences.setBoolean(DARK_THEME, true)
                preferences.setString(LANGUAGE, "unknown")
                assertEquals(SettingsState(ThemeMode.DARK, Language.SYSTEM), model.state.first())
            }
        }

    @Test
    fun failedWriteLeavesSelectionUnchangedAndCanBeRetried() =
        withPreferences { file ->
            session(file) { model, _ ->
                assertEquals(SettingsState(), model.state.first())
                // A directory in place of the file prevents DataStore from committing its temporary file.
                check(file.mkdir())
                model.selectTheme(ThemeMode.DARK)
                model.await(SettingsState(saveFailed = true))
                check(file.delete())
                model.selectTheme(ThemeMode.DARK)
                model.await(SettingsState(ThemeMode.DARK))
            }
            session(file) { model, _ ->
                assertEquals(SettingsState(ThemeMode.DARK), model.state.first())
            }
        }

    private suspend fun SettingsViewModel.await(expected: SettingsState) {
        withTimeout(5_000) { state.first { it == expected } }
    }

    private fun withPreferences(block: suspend (File) -> Unit) {
        val directory = createTempDirectory().toFile()
        try {
            runBlocking { block(directory.resolve("test.preferences_pb")) }
        } finally {
            directory.deleteRecursively()
        }
    }

    private suspend fun session(file: File, block: suspend (SettingsViewModel, AppPreferences) -> Unit) {
        val job = Job()
        val store = PreferenceDataStoreFactory.create(scope = CoroutineScope(Dispatchers.IO + job)) { file }
        val app =
            koinApplication {
                modules(
                    StorageDataStoreModule,
                    StorageCommonModule,
                    DataModule,
                    DomainModule,
                    SettingsModule,
                    module { single { store } },
                )
            }
        try {
            block(app.koin.get(), app.koin.get())
        } finally {
            app.close()
            job.cancelAndJoin()
        }
    }
}
