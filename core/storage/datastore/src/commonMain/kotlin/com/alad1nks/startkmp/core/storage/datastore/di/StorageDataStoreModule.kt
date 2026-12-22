package com.alad1nks.startkmp.core.storage.datastore.di

import androidx.datastore.core.handlers.ReplaceFileCorruptionHandler
import androidx.datastore.preferences.core.PreferenceDataStoreFactory
import androidx.datastore.preferences.core.Preferences
import androidx.datastore.preferences.core.emptyPreferences
import com.alad1nks.startkmp.core.storage.common.AppPreferences
import com.alad1nks.startkmp.core.storage.datastore.AppPreferencesImpl
import com.alad1nks.startkmp.core.storage.datastore.PreferenceDataStoreProduceFile
import com.alad1nks.startkmp.core.storage.datastore.settingsMigrations
import org.koin.dsl.module

internal val resetCorruptPreferences = ReplaceFileCorruptionHandler<Preferences> { emptyPreferences() }

val StorageDataStoreModule =
    module {
        single {
            PreferenceDataStoreFactory.createWithPath(
                corruptionHandler = resetCorruptPreferences,
                migrations = settingsMigrations(),
            ) { PreferenceDataStoreProduceFile }
        }
        single<AppPreferences> { AppPreferencesImpl(get()) }
    }
