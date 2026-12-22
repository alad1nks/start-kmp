package com.alad1nks.startkmp.core.storage.datastore

import androidx.datastore.core.DataMigration
import androidx.datastore.preferences.core.Preferences
import okio.Path
import okio.Path.Companion.toPath
import org.koin.android.ext.koin.androidContext
import org.koin.core.scope.Scope

actual val Scope.PreferenceDataStoreProduceFile: Path
    get() = androidContext().filesDir.resolve(STORAGE_DATA_STORE_FILE_NAME).absolutePath.toPath()

internal actual fun settingsMigrations(): List<DataMigration<Preferences>> = emptyList()
