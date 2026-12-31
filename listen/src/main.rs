//! rastreo-listen detect LID VAD         prints the language spoken
//! rastreo-listen text MODEL VAD LANG    prints the transcript
//! Both read 16 kHz mono f32le audio from standard input.
use std::error::Error;
use std::io::Read;

const THREADS: usize = 4;

fn main() -> Result<(), Box<dyn Error>> {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let mut bytes = Vec::new();
    std::io::stdin().read_to_end(&mut bytes)?;
    let audio: Vec<f32> = bytes.chunks_exact(4).map(|b| f32::from_le_bytes([b[0], b[1], b[2], b[3]])).collect();
    drop(bytes);
    match args.iter().map(String::as_str).collect::<Vec<_>>()[..] {
        ["detect", lid, vad] => {
            let mut model = tinyasr::lid::Model::from_bytes(&std::fs::read(lid)?)?;
            model.set_vad(&std::fs::read(vad)?)?;
            let speech = model.speech(&audio).filter(|s| !s.is_empty()).ok_or("no speech was heard")?;
            let scores = model.predict(&speech, tinyasr::lid::Mode::Exact);
            println!("{}", model.top(&scores, 1).first().ok_or("no language was found")?.0);
        }
        ["text", model, vad, lang] => {
            let mut models = tinyasr::Models::load(tinyasr::Files { asr: &std::fs::read(model)?, vad: &std::fs::read(vad)? })?;
            models.set_threads(THREADS);
            let job = tinyasr::Transcription::new(&models, &audio, &[lang], tinyasr::DEFAULT_BEAM);
            for word in job.flatten() {
                print!("{}{}", if word.join { "" } else { " " }, word.text);
            }
            println!();
        }
        _ => return Err("usage: detect LID VAD | text MODEL VAD LANG".into()),
    }
    Ok(())
}
