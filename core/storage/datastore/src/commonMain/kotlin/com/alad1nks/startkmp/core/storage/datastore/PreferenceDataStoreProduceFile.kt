package com.alad1nks.startkmp.core.storage.datastore

import androidx.datastore.core.DataMigration
import androidx.datastore.preferences.core.Preferences
import okio.Path
import org.koin.core.scope.Scope

expect val Scope.PreferenceDataStoreProduceFile: Path

internal expect fun settingsMigrations(): List<DataMigration<Preferences>>
