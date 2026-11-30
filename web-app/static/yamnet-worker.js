const packageUrl = "https://cdn.jsdelivr.net/npm/@mediapipe/tasks-audio@1.2.3";
const modelUrl = "https://storage.googleapis.com/mediapipe-models/audio_classifier/yamnet/float32/1/yamnet.tflite";

let classifierPromise;

async function createClassifier() {
  const { AudioClassifier, FilesetResolver } = await import(`${packageUrl}/audio_bundle.mjs`);
  const fileset = await FilesetResolver.forAudioTasks(`${packageUrl}/wasm`);
  return AudioClassifier.createFromOptions(fileset, {
    baseOptions: { modelAssetPath: modelUrl },
  });
}

self.onmessage = async ({ data: { version, samples, sampleRate, audio } }) => {
  try {
    classifierPromise ??= createClassifier().catch((error) => {
      classifierPromise = undefined;
      throw error;
    });
    const classifier = await classifierPromise;
    const windows = classifier.classify(samples, sampleRate);
    const totals = new Map();
    for (const window of windows) {
      for (const classification of window.classifications) {
        for (const { index, categoryName, score } of classification.categories) {
          const total = totals.get(index);
          if (total) total.score += score;
          else totals.set(index, { name: categoryName, score });
        }
      }
    }
    const results = [...totals.values()]
      .sort((first, second) => second.score - first.score)
      .slice(0, 5)
      .map(({ name, score }) => ({ name, score: score / windows.length }));
    self.postMessage({ version, results, audio });
  } catch (error) {
    self.postMessage({ version, error: error.message });
  }
};
