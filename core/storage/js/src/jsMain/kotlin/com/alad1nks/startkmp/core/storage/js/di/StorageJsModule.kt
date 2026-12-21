package com.alad1nks.startkmp.core.storage.js.di

import com.alad1nks.startkmp.core.storage.common.AppPreferences
import com.alad1nks.startkmp.core.storage.js.AppPreferencesImpl
import org.koin.dsl.bind
import org.koin.dsl.module
import org.koin.dsl.onClose

val StorageJsModule =
    module {
        single { AppPreferencesImpl() } onClose { it?.close() } bind AppPreferences::class
    }
