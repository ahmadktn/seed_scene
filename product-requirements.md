:::writing{variant="document" id="73184"}
# Product Requirements Document

## AI Visual Prompt & Storyboard Assistant

**AI Model:** IBM Granite 3.3 2B Instruct  
**Interface:** Gradio  
**Programming Language:** Python  
**Role:** Project Owner / Product Analyst

---

## 1. Introduction

The AI Visual Prompt & Storyboard Assistant is an AI-powered application designed to help users transform simple ideas and stories into detailed visual prompts and organised storyboard descriptions.

The application uses IBM Granite 3.3 2B Instruct to understand user input and generate relevant text-based outputs.

## 2. Problem Statement

Creating detailed visual prompts and organising stories into storyboard scenes can require time, creativity and experience.

Some users may struggle to describe scenes clearly or organise their ideas into a logical sequence.

This application aims to simplify the process by using an AI language model to generate and improve visual descriptions.

## 3. Project Aim

To develop an AI-powered application that assists users in generating detailed visual prompts, creating storyboards and enhancing existing scene descriptions.

## 4. Application Use Cases

### Use Case 1: AI Visual Prompt Generation

**Description:** Allows users to enter a simple idea and receive a detailed visual prompt.

**Input:** A short idea or description.

**Process:** IBM Granite processes the input and expands it with relevant visual details.

**Output:** A detailed text-based visual prompt.

### Use Case 2: AI Storyboard Creation

**Description:** Allows users to enter a story idea and receive an organised sequence of storyboard scenes.

**Input:** A short story or storyline.

**Process:** IBM Granite analyses the story and divides it into logically ordered scenes.

**Output:** Numbered scenes with titles and visual descriptions.

### Use Case 3: Scene Enhancement

**Description:** Allows users to improve an existing scene description.

**Input:** An existing scene description.

**Process:** IBM Granite improves the description by adding relevant visual details such as lighting, atmosphere, setting and camera perspective.

**Output:** An enhanced scene description that preserves the original meaning.

## 5. Functional Requirements

The application shall:

- **FR01:** Allow users to enter text describing an idea, story or scene.
- **FR02:** Generate detailed visual prompts from user input.
- **FR03:** Generate organised storyboard scenes from a story.
- **FR04:** Enhance existing scene descriptions.
- **FR05:** Connect to IBM Granite 3.3 2B Instruct to process user requests.
- **FR06:** Display generated results clearly.
- **FR07:** Allow users to copy generated results.
- **FR08:** Validate user input and display a message when required input is missing.
- **FR09:** Display an appropriate error message when AI generation fails.

## 6. Non-Functional Requirements

- **Usability:** The interface should be simple and easy to understand.
- **Performance:** The application should generate responses within a reasonable time, depending on available computing resources.
- **Reliability:** The application should handle invalid input and generation errors without crashing.
- **Maintainability:** The code should be organised so developers can update and improve it.
- **Compatibility:** The application should run in supported modern web browsers.
- **Security:** User input should be handled safely, and sensitive configuration details such as API keys should not be exposed.
- **Scalability:** The application structure should allow additional features to be introduced in the future.

## 7. Acceptance Criteria

### Use Case 1: Visual Prompt Generation

- The user can enter a non-empty idea.
- The application sends the input to IBM Granite.
- The generated output contains relevant visual details.
- The output relates to the original idea.
- The result is displayed clearly.
- Empty input produces an understandable validation message.

### Use Case 2: Storyboard Creation

- The user can enter a story idea.
- The application generates multiple scenes.
- Scenes are presented in a logical order.
- Each scene has a number or title and a visual description.
- The generated scenes remain relevant to the original story.
- Empty input produces an understandable validation message.

### Use Case 3: Scene Enhancement

- The user can enter an existing scene description.
- The application generates an improved description.
- The enhanced description preserves the original subject and meaning.
- Relevant visual details are added.
- The result is displayed clearly.
- Empty input produces an understandable validation message.

### Overall Application

- All three main features are accessible through the application.
- The application successfully connects to IBM Granite.
- Users can view and copy generated results.
- Errors are handled without crashing the application.

## 8. Expected Application Workflow

1. User opens the application.
2. User selects a feature.
3. User enters an idea, story or scene description.
4. The application validates the input.
5. The input is sent to IBM Granite 3.3 2B Instruct.
6. Granite processes the request and generates a response.
7. The application displays the generated result.
8. The user reviews and copies the result.

## 9. Scope and Limitations

The initial version focuses on text-based visual prompt generation, storyboard creation and scene enhancement.

The application does not generate actual images or videos. Image generation may be considered as a future enhancement through integration with a separate image-generation model.

The quality and speed of generated responses depend on the model, input quality and available computing resources.

## 10. Conclusion

This document defines the main use cases, functional requirements, non-functional requirements, acceptance criteria and expected workflow of the AI Visual Prompt & Storyboard Assistant.

It provides a guide for the development team and a basis for testing the application against its expected requirements.
:::