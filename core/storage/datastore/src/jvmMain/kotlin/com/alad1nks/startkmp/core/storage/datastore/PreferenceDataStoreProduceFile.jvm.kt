package com.alad1nks.startkmp.core.storage.datastore

import androidx.datastore.core.DataMigration
import androidx.datastore.preferences.core.Preferences
import okio.Path
import okio.Path.Companion.toOkioPath
import org.koin.core.scope.Scope
import java.io.File

actual val Scope.PreferenceDataStoreProduceFile: Path
    get() = desktopSettingsFile().toOkioPath()

internal fun desktopSettingsFile(
    home: File = File(System.getProperty("user.home")),
    os: String = System.getProperty("os.name"),
    env: (String) -> String? = System::getenv,
): File {
    fun directory(name: String) = env(name)?.let(::File)?.takeIf { it.isAbsolute }

    val base =
        when {
            os.startsWith("Mac") -> home.resolve("Library/Application Support")
            os.startsWith("Windows") -> directory("APPDATA") ?: home.resolve("AppData/Roaming")
            else -> directory("XDG_CONFIG_HOME") ?: home.resolve(".config")
        }
    return base.resolve("com.alad1nks.startkmp").resolve(STORAGE_DATA_STORE_FILE_NAME)
}

internal actual fun settingsMigrations(): List<DataMigration<Preferences>> {
    val legacy = File(System.getProperty("java.io.tmpdir"), STORAGE_DATA_STORE_FILE_NAME)
    return listOf(DesktopSettingsMigration(legacy, desktopSettingsFile()))
}
