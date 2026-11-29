## ADDED Requirements

### Requirement: Self-contained DistilBETO inference
The production image SHALL serve predictions using a versioned DistilBETO bundle and local inference dependencies.

#### Scenario: Both prediction endpoints use the configured bundle
- **WHEN** FastAPI is started with a valid DistilBETO bundle and no outbound network access
- **THEN** single and batch predictions return the existing prediction fields and identify the configured model release version

#### Scenario: Invalid bundle
- **WHEN** the bundle is missing or fails to load
- **THEN** `/health` returns HTTP 503 and the prediction endpoints cannot return a successful prediction

### Requirement: Release-triggered deployment
The VM-connected runner SHALL deploy only stable published private deployment releases and SHALL pin the API source and model artifact for each deployment.

#### Scenario: First deployment or a new model version
- **WHEN** a stable private deployment release is published and its pinned model is absent on the VM
- **THEN** the runner downloads and validates the exact artifact, installs it under its versioned path, starts the release's Docker container with a read-only mount, and verifies a prediction and the model version

#### Scenario: Existing model version
- **WHEN** a stable release references a matching bundle already staged on the VM
- **THEN** deployment reuses the verified local bundle

#### Scenario: Failed preflight
- **WHEN** the artifact cannot be verified or the image cannot be built
- **THEN** deployment fails without replacing the current container

#### Scenario: Recovery after replacement
- **WHEN** a new container fails the prediction check
- **THEN** deployment reports the failure and the documented procedure can restore the previous known-good pair if one exists
