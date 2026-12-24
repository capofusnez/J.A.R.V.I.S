package it.capofusnez.ultron

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent

/** Dopo un riavvio del telefono rimette in programma i promemoria che non erano ancora scattati. */
class AvvioReceiver : BroadcastReceiver() {
    override fun onReceive(c: Context, i: Intent) {
        val p = c.getSharedPreferences("allarmi", Context.MODE_PRIVATE)
        val ora = System.currentTimeMillis()
        for ((chiave, v) in p.all) {
            val s = (v as? String) ?: continue
            val quando = s.substringBefore('|').toLongOrNull() ?: continue
            val id = chiave.toIntOrNull() ?: continue
            if (quando > ora) Ponte.programma(c, id, quando, s.substringAfter('|')) else p.edit().remove(chiave).apply()
        }
    }
}
