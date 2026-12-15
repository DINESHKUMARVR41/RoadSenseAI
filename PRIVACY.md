# Privacy and security

RoadSense AI is intended for footage that the operator is legally authorised to access. Obtain camera-owner permission and comply with applicable Indian privacy, CCTV, public-space, employment and data-protection requirements before processing.

## Data handling
- Uploaded video is stored locally under `data/uploads`; generated PDFs and heatmaps are stored under `data/outputs`.
- SQLite stores video paths, detections, track coordinates, candidate-event evidence, reviews and alerts.
- Track IDs are generated within a single analysis. They are not identities and must not be linked across cameras or sessions.
- No facial recognition, face embeddings, number-plate recognition or cross-camera personal identity tracking is implemented.
- The current build does not automatically blur faces or number plates. Avoid collecting or sharing unnecessary identifiable footage.
- Live sessions and their in-memory stream frames are cleared when the backend process exits. Uploaded videos persist until manually deleted.
- Configure access controls and retention/deletion procedures on the host. This prototype does not provide user authentication, role-based authorization, encrypted storage or a retention scheduler.

## Camera credentials
- Never commit RTSP URLs, passwords, tokens, `.env` files or camera configuration exports.
- Use only trusted local networks. RTSP credentials may be included in the connection URL sent to the local API and could be exposed by local process/network logs; do not expose the API to untrusted networks.
- API status responses intentionally do not return the full source URL.
- Use HTTPS/reverse-proxy authentication and a credential vault before any multi-user or remote deployment.

## Interpretation
Candidate proximity is measured in image pixels and is not physical distance. The system does not establish TTC, PET, speed, crash probability, or confirmed near-miss. Alerts are screening prompts requiring human review. Engineering interventions require qualified local engineering review.
