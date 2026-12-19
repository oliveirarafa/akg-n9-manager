.pragma library

function presets() {
    const rows = [
        ["daily", "Uso diário", "Daily use", "audio-headphones", 5, 1, 1, 0, 0, 30],
        ["study", "Estudos e concentração", "Study and focus", "accessories-text-editor", 7, 0, 1, 0, 0, 30],
        ["gaming", "Jogos", "Gaming", "applications-games", 7, 1, 1, 0, 3, 60],
        ["movies", "Filmes e séries", "Movies and TV", "video-display", 7, 1, 1, 0, 2, 60],
        ["meetings", "Trabalho e reuniões", "Work and meetings", "audio-input-microphone", 5, 1, 1, 0, 0, 60],
        ["battery", "Economia de bateria", "Battery saver", "battery", 0, 0, 0, 0, 0, 15],
        ["hifi", "Música de alta fidelidade", "High fidelity music", "audio-x-generic", 5, 1, 1, 1, 0, 30]
    ]
    return rows.map(r => {
        const changes = {mode: r[4] ? "anc" : "off", anc_adapt: r[5], auto_comp: r[6], hires: r[7],
                         audio3d: r[8] ? {on: 1, type: r[8]} : {on: 0}, eq_bass: 0, safesound: 1,
                         audio_mode: r[0] === "meetings" ? 9 : 8, voice_prompt: 0,
                         auto_off: {on: 1, min: r[9]}}
        if (r[4])
            changes.anc_level = r[4]
        if (r[0] === "meetings")
            Object.assign(changes, {limiter: 1, sound_effect: 5, mic_effect: 1})
        return {id: r[0], pt: r[1], name: r[2], icon: r[3], favorite: true, changes: changes}
    })
}
