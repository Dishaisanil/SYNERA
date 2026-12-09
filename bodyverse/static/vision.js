
document.addEventListener("DOMContentLoaded", () => {
    const video = document.getElementById("camVideo");
    const canvas = document.getElementById("camCanvas");
    const preview = document.getElementById("imagePreview");
    const placeholder = document.getElementById("previewPlaceholder");
    const dropZone = document.getElementById("cameraDropZone");

    const fileInput = document.getElementById("photoUpload");
    const startBtn = document.getElementById("startCameraBtn");
    const captureBtn = document.getElementById("captureBtn");
    const resumeLiveBtn = document.getElementById("resumeLiveBtn");
    const uploadScanBtn = document.getElementById("uploadScanBtn");
    const stopBtn = document.getElementById("stopCameraBtn");

    const message = document.getElementById("visionMessage");
    const resultBox = document.getElementById("visionResult");

    let cameraStream = null;
    let selectedImage = null;

    function showMessage(text, isError = false) {
        message.textContent = text;
        message.classList.toggle("error-text", isError);
    }

    function clearResult() {
        resultBox.hidden = true;
        document.getElementById("modelFaceResults")?.remove();
    }

    function stopCamera(preservePreview = false) {
        if (cameraStream) {
            cameraStream.getTracks().forEach((track) => track.stop());
            cameraStream = null;
        }

        video.srcObject = null;
        video.hidden = true;
        captureBtn.disabled = true;
        stopBtn.disabled = true;
        startBtn.disabled = false;

        if (resumeLiveBtn) {
            resumeLiveBtn.hidden = true;
        }

        if (!preservePreview && preview.hidden) {
            placeholder.hidden = false;
        }
    }

    function showPreview(source) {
        video.hidden = true;
        preview.hidden = false;
        placeholder.hidden = true;
        preview.src = source;

        if (resumeLiveBtn) {
            resumeLiveBtn.hidden = !cameraStream;
        }
    }

    // Safely create text elements
    function createTextElement(tag, className, text) {
        const element = document.createElement(tag);

        if (className) {
            element.className = className;
        }

        element.textContent = text || "";
        return element;
    }

    // Display the updated daily care routine
    function displaySkincareRoutine(routine) {
        if (!routine || typeof routine !== "object") {
            console.warn("Routine was not returned:", routine);
            return;
        }

        const section = document.createElement("section");
        section.id = "skincareRoutine";
        section.className = "routine-panel";

        const header = document.createElement("div");
        header.className = "routine-header";

        const headerContent = document.createElement("div");

        headerContent.appendChild(
            createTextElement("h3", "", "Daily Care Routine")
        );

        headerContent.appendChild(
            createTextElement(
                "p",
                "routine-subtitle",
                "Simple general care suggestions from your experimental image analysis."
            )
        );

        headerContent.appendChild(
            createTextElement(
                "span",
                "routine-profile",
                `Image profile: ${routine.skin_profile || "General"}`
            )
        );

        header.appendChild(headerContent);
        section.appendChild(header);

        const routineSections = document.createElement("div");
        routineSections.className = "routine-sections";

        const groups = [
            {
                title: "Morning Routine",
                key: "morning_routine",
                time: "Morning"
            },
            {
                title: "Daytime Care",
                key: "daytime_care",
                time: "Daytime"
            },
            {
                title: "Evening Routine",
                key: "evening_routine",
                time: "Evening"
            }
        ];

        groups.forEach((group) => {
            const steps = routine[group.key];

            if (!Array.isArray(steps) || steps.length === 0) {
                return;
            }

            const groupBox = document.createElement("div");
            groupBox.className = "routine-group";

            groupBox.appendChild(
                createTextElement("h4", "", group.title)
            );

            const list = document.createElement("div");
            list.className = "routine-list";

            steps.forEach((step) => {
                const card = document.createElement("article");
                card.className = "routine-card";

                card.appendChild(
                    createTextElement(
                        "span",
                        "routine-time",
                        step.time || group.time
                    )
                );

                card.appendChild(
                    createTextElement(
                        "h5",
                        "",
                        step.title || "General care"
                    )
                );

                card.appendChild(
                    createTextElement(
                        "p",
                        "",
                        step.description || ""
                    )
                );

                list.appendChild(card);
            });

            groupBox.appendChild(list);
            routineSections.appendChild(groupBox);
        });

        section.appendChild(routineSections);

        // Routine notes
        if (Array.isArray(routine.notes) && routine.notes.length > 0) {
            const notesBox = document.createElement("div");
            notesBox.className = "routine-notes";

            notesBox.appendChild(
                createTextElement("h4", "", "Important Notes")
            );

            const notesList = document.createElement("ul");

            routine.notes.forEach((note) => {
                const item = document.createElement("li");
                item.textContent = note;
                notesList.appendChild(item);
            });

            notesBox.appendChild(notesList);
            section.appendChild(notesBox);
        }

        // General educational disclaimer
        section.appendChild(
            createTextElement(
                "p",
                "routine-notes",
                "These suggestions are general educational information. Image-based estimates may be inaccurate and are not medical measurements or diagnoses. Use gentle products and follow product labels."
            )
        );

        // Add routine below model results
        const modelSection = document.getElementById("modelFaceResults");

        if (modelSection) {
            modelSection.appendChild(section);
        } else {
            resultBox.appendChild(section);
        }
    }

    // Display image-quality results and trained model estimates
    function displayResults(data) {
        const faceEl = document.getElementById("faceCount");
        const count = Number.isFinite(data.face_count) ? data.face_count : 0;

        faceEl.textContent =
            data.face_visibility ||
            (count === 1 ? "1 face detected" : `${count} faces detected`);

        document.getElementById("lightingResult").textContent =
            data.lighting || "--";

        document.getElementById("clarityResult").textContent =
            data.clarity || "--";

        document.getElementById("brightnessResult").textContent =
            data.brightness !== undefined
                ? `${data.brightness}/255`
                : "--";

        const overallEl = document.getElementById("overallResult");
        overallEl.textContent = data.overall || "--";
        overallEl.className = "";

        if (data.overall === "Good") {
            overallEl.classList.add("quality-good");
        } else if (data.overall === "Fair") {
            overallEl.classList.add("quality-fair");
        } else if (data.overall === "Needs Improvement") {
            overallEl.classList.add("quality-poor");
        }

        document.getElementById("visionDisclaimer").textContent =
            data.disclaimer ||
            "Educational image-analysis demonstration only. Not a medical assessment.";

        const tipsList = document.getElementById("visionTips");
        tipsList.replaceChildren();

        const tips = Array.isArray(data.tips) ? data.tips : [];

        if (tips.length === 0) {
            tipsList.appendChild(
                createTextElement(
                    "li",
                    "",
                    "No additional image-quality suggestions."
                )
            );
        } else {
            tips.forEach((tip) => {
                tipsList.appendChild(
                    createTextElement("li", "", tip)
                );
            });
        }

        // Remove previous model results
        document.getElementById("modelFaceResults")?.remove();

        const faceHealth = data.face_health;
        const metrics = faceHealth?.metrics;

        if (metrics && typeof metrics === "object") {
            const section = document.createElement("section");
            section.id = "modelFaceResults";
            section.className = "model-face-results";

            section.appendChild(
                createTextElement(
                    "h3",
                    "",
                    "BODYVERSE AI Model Results"
                )
            );

            section.appendChild(
                createTextElement(
                    "p",
                    "model-result-description",
                    "Experimental image-pattern estimates from the trained model."
                )
            );

            const grid = document.createElement("div");
            grid.className = "model-metrics-grid";

            const metricNames = {
                pimples: "Pimples & Acne",
                dark_circles: "Dark Circles",
                eye_fatigue: "Under-Eye Appearance",
                redness: "Redness",
                skin_type: "Skin Type"
            };

            function getMetricValue(metric) {
                if (metric === null || metric === undefined) {
                    return "Not available";
                }

                if (typeof metric !== "object") {
                    return String(metric);
                }

                const keys = [
                    "prediction",
                    "label",
                    "value",
                    "class",
                    "result",
                    "status"
                ];

                for (const key of keys) {
                    if (metric[key] !== undefined) {
                        return String(metric[key]);
                    }
                }

                return "Prediction available";
            }

            Object.entries(metricNames).forEach(([key, label]) => {
                if (metrics[key] === undefined) return;

                const metric = metrics[key];

                const card = document.createElement("article");
                card.className = "model-metric-card";

                card.appendChild(
                    createTextElement("h4", "", label)
                );

                card.appendChild(
                    createTextElement(
                        "p",
                        "model-metric-value",
                        getMetricValue(metric)
                    )
                );

                if (metric && typeof metric === "object") {
                    const rawConfidence = Number(metric.confidence);

                    if (Number.isFinite(rawConfidence)) {
                        const percentage = Math.max(
                            0,
                            Math.min(
                                100,
                                rawConfidence <= 1
                                    ? rawConfidence * 100
                                    : rawConfidence
                            )
                        );

                        card.appendChild(
                            createTextElement(
                                "p",
                                "model-confidence",
                                `Model confidence: ${percentage.toFixed(1)}%`
                            )
                        );

                        const track = document.createElement("div");
                        track.className = "model-confidence-track";

                        const fill = document.createElement("div");
                        fill.className = "model-confidence-fill";
                        fill.style.width = `${percentage}%`;

                        track.appendChild(fill);
                        card.appendChild(track);
                    }
                }

                grid.appendChild(card);
            });

            section.appendChild(grid);

            section.appendChild(
                createTextElement(
                    "p",
                    "model-result-note",
                    "These are experimental model predictions, not medical measurements or diagnoses."
                )
            );

            resultBox.appendChild(section);

            // Display updated routine below the model predictions
            displaySkincareRoutine(faceHealth.skincare_routine);

        } else {
            console.warn("Model metrics missing from API response:", data);

            showMessage(
                "Image quality analysis completed, but model metrics were not returned.",
                true
            );
        }

        document.getElementById("resultStatus").textContent = "Completed";
        resultBox.hidden = false;
    }

    async function scanImage(dataUrl) {
        clearResult();
        showMessage("Analyzing image. Please wait...");

        captureBtn.disabled = true;
        uploadScanBtn.disabled = true;

        try {
            const response = await fetch("/api/vision-scan", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify({
                    image: dataUrl
                })
            });

            const data = await response.json();

            if (!response.ok || !data.ok) {
                throw new Error(data.error || "Image scan failed.");
            }

            displayResults(data);

            if (data.face_health?.metrics) {
                showMessage("Image and model analysis completed successfully.");
            }
        } catch (error) {
            console.error(error);
            showMessage(`Scan error: ${error.message}`, true);
        } finally {
            captureBtn.disabled = !cameraStream;
            uploadScanBtn.disabled = !selectedImage;
        }
    }

    function handleSelectedFile(file) {
        if (!file) return;

        const allowedTypes = [
            "image/jpeg",
            "image/png",
            "image/webp"
        ];

        const hasValidMime = allowedTypes.includes(file.type);
        const hasValidExt = /\.(jpe?g|png|webp)$/i.test(file.name || "");

        if (!hasValidMime && !(file.type === "" && hasValidExt)) {
            showMessage("Please select a JPEG, PNG, or WEBP image.", true);
            fileInput.value = "";
            return;
        }

        if (file.size === 0) {
            showMessage("Selected file is empty.", true);
            fileInput.value = "";
            return;
        }

        if (file.size > 5 * 1024 * 1024) {
            showMessage("Image is too large. Maximum size is 5 MB.", true);
            fileInput.value = "";
            return;
        }

        stopCamera(true);
        clearResult();

        const reader = new FileReader();

        reader.onload = () => {
            selectedImage = reader.result;
            showPreview(selectedImage);
            uploadScanBtn.disabled = false;
            showMessage("Image loaded. Click 'Scan Uploaded Image' to analyze.");
        };

        reader.onerror = () => {
            showMessage("Could not read the selected image.", true);
        };

        reader.readAsDataURL(file);
    }

    // Start camera
    startBtn.addEventListener("click", async () => {
        try {
            if (!navigator.mediaDevices?.getUserMedia) {
                throw new Error(
                    "Camera API unavailable. Open this page over localhost or HTTPS."
                );
            }

            stopCamera();
            showMessage("Requesting camera access...");

            cameraStream = await navigator.mediaDevices.getUserMedia({
                video: {
                    facingMode: "user",
                    width: { ideal: 1280 },
                    height: { ideal: 720 }
                },
                audio: false
            });

            video.srcObject = cameraStream;
            video.hidden = false;
            preview.hidden = true;
            preview.removeAttribute("src");
            placeholder.hidden = true;

            if (resumeLiveBtn) {
                resumeLiveBtn.hidden = true;
            }

            await video.play();

            captureBtn.disabled = false;
            stopBtn.disabled = false;
            startBtn.disabled = true;

            selectedImage = null;
            fileInput.value = "";
            uploadScanBtn.disabled = true;

            clearResult();
            showMessage("Camera is live. Click 'Capture & Scan' when ready.");

        } catch (error) {
            stopCamera();

            let detail = error.message || "Unable to access camera.";

            if (error.name === "NotAllowedError") {
                detail =
                    "Camera permission was denied. Allow camera access or upload an image instead.";
            } else if (error.name === "NotFoundError") {
                detail = "No webcam device was found. You can upload an image instead.";
            } else if (error.name === "NotReadableError") {
                detail = "Camera is currently in use by another application.";
            }

            showMessage(`Camera error: ${detail}`, true);
        }
    });

    // Capture webcam image and scan
    captureBtn.addEventListener("click", async () => {
        if (!cameraStream || !video.videoWidth || !video.videoHeight) {
            showMessage(
                "Please start the camera and wait for video preview.",
                true
            );
            return;
        }

        canvas.width = video.videoWidth;
        canvas.height = video.videoHeight;

        const context = canvas.getContext("2d");
        context.drawImage(video, 0, 0, canvas.width, canvas.height);

        const imageData = canvas.toDataURL("image/jpeg", 0.85);
        showPreview(imageData);

        await scanImage(imageData);
    });

    // Resume live preview
    if (resumeLiveBtn) {
        resumeLiveBtn.addEventListener("click", () => {
            if (!cameraStream) return;

            preview.hidden = true;
            placeholder.hidden = true;
            video.hidden = false;
            resumeLiveBtn.hidden = true;

            showMessage("Live camera preview resumed.");
        });
    }

    // Stop camera
    stopBtn.addEventListener("click", () => {
        const hadPreview = !preview.hidden;
        stopCamera(hadPreview);
        showMessage("Camera stopped.");
    });

    // Upload image
    fileInput.addEventListener("change", (event) => {
        const file = event.target.files?.[0];
        handleSelectedFile(file);
    });

    // Drag and drop upload
    if (dropZone) {
        ["dragenter", "dragover"].forEach((evtName) => {
            dropZone.addEventListener(evtName, (event) => {
                event.preventDefault();
                dropZone.classList.add("drag-active");
            });
        });

        ["dragleave", "drop"].forEach((evtName) => {
            dropZone.addEventListener(evtName, (event) => {
                event.preventDefault();
                dropZone.classList.remove("drag-active");
            });
        });

        dropZone.addEventListener("drop", (event) => {
            const file = event.dataTransfer?.files?.[0];
            handleSelectedFile(file);
        });
    }

    // Scan uploaded image
    uploadScanBtn.addEventListener("click", async () => {
        if (!selectedImage) {
            showMessage("Please upload an image first.", true);
            return;
        }

        await scanImage(selectedImage);
    });

    // Stop camera when leaving page
    window.addEventListener("beforeunload", () => stopCamera(false));
});
