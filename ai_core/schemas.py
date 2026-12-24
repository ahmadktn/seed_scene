"""Pydantic schemas defining the SeedScene AI core integration contract."""

from typing import Literal

from pydantic import BaseModel, Field

ModeType = Literal["image", "video"]
StyleType = Literal["realistic", "cartoon", "cinematic"]
FormatType = Literal["structured", "prose", "tags", "midjourney", "script"]


class ImagePromptOutput(BaseModel):
    mode: Literal["image"] = "image"
    style: StyleType
    subject: str = Field(..., min_length=1)
    setting: str = Field(..., min_length=1)
    lighting: str = Field(..., min_length=1)
    colors: str = Field(..., min_length=1)
    camera_angle: str = Field(..., min_length=1)
    mood: str = Field(..., min_length=1)
    final_prompt: str = Field(..., min_length=1)
    negative_prompt: str = Field(default="")


class VideoScene(BaseModel):
    scene: int = Field(..., ge=1, le=3)
    duration_sec: int = Field(..., ge=1, le=15)
    visual: str = Field(..., min_length=1)
    action: str = Field(..., min_length=1)
    camera: str = Field(..., min_length=1)
    lighting_colors: str = Field(..., min_length=1)
    mood: str = Field(..., min_length=1)


class VideoStoryboardOutput(BaseModel):
    mode: Literal["video"] = "video"
    style: StyleType
    title: str = Field(..., min_length=1)
    scenes: list[VideoScene] = Field(..., min_length=3, max_length=3)
    combined_prompt: str = Field(..., min_length=1)
