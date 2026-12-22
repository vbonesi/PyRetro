package com.pyretro.app

import android.content.Context
import androidx.work.*
import java.util.concurrent.TimeUnit

/** Envia os saves pendentes ([PendingSaves]) quando houver rede, mesmo com o PyRetro fechado, e insiste até conseguir. */
class SavesWorker(context: Context, params: WorkerParameters) : Worker(context, params) {
    override fun doWork(): Result {
        if (!AppSync.enabled) return Result.retry()
        val store = LibraryStore(applicationContext)
        return if (GameSaveSync.pending(store, GoogleDrive(applicationContext, store.prefs))) Result.success() else Result.retry()
    }
    companion object {
        fun enqueue(context: Context) {
            WorkManager.getInstance(context).enqueueUniqueWork("pyretro-saves-now", ExistingWorkPolicy.REPLACE,
                OneTimeWorkRequest.Builder(SavesWorker::class.java).setInitialDelay(20, TimeUnit.SECONDS)
                    .setConstraints(Constraints.Builder().setRequiredNetworkType(NetworkType.CONNECTED).build())
                    .setBackoffCriteria(BackoffPolicy.EXPONENTIAL, 30, TimeUnit.SECONDS).build())
        }
    }
}
