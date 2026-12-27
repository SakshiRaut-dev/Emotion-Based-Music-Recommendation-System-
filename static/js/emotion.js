
let modelsLoaded = false;

async function loadEmotionModels() {
    if (modelsLoaded) return;

    const MODEL_URL = "/static/models";

    await Promise.all([
        faceapi.nets.tinyFaceDetector.loadFromUri(MODEL_URL),
        faceapi.nets.faceExpressionNet.loadFromUri(MODEL_URL)
    ]);

    modelsLoaded = true;
}


window.detectMoodFromFace = async function(video) {
    try {
        await loadEmotionModels();

        const moodMap = {
            happy: "happy",
            sad: "sad",
            angry: "angry",
            neutral: "relaxed",
            surprised: "excited",
            fearful: "sad",
            disgusted: "angry"
        };

        let predictions = [];

        for (let i = 0; i < 3; i++) {
            const result = await faceapi
                .detectSingleFace(
                    video,
                    new faceapi.TinyFaceDetectorOptions({
                        inputSize: 160,
                        scoreThreshold: 0.5
                    })
                )
                .withFaceExpressions();

            if (result) {
                const expressions = result.expressions;

                const detected = Object.keys(expressions).reduce(
                    (a, b) => expressions[a] > expressions[b] ? a : b
                );

                predictions.push(moodMap[detected] || "relaxed");
            }

            await new Promise(resolve => setTimeout(resolve, 150));
        }

        if (predictions.length === 0) {
            alert("Face not detected. Please face the camera.");
            return null;
        }

        const counts = {};

        predictions.forEach(mood => {
            counts[mood] = (counts[mood] || 0) + 1;
        });

        const finalMood = Object.keys(counts).reduce(
            (a, b) => counts[a] > counts[b] ? a : b
        );

        console.log("Predictions:", predictions);
        console.log("Final mood:", finalMood);

        return finalMood;

    } catch (error) {
        console.error("Emotion detection error:", error);
        alert("Emotion detection failed!");
        return null;
    }
};
