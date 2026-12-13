from pydantic import BaseModel, ConfigDict, Field, model_validator


class TestCaseInput(BaseModel):
    position: int = Field(ge=1, le=1000)
    input_data: str = Field(max_length=20000)
    expected_output: str = Field(max_length=20000)
    is_sample: bool = False
    is_hidden: bool = True

    @model_validator(mode="after")
    def validate_visibility(self):
        if self.is_sample and self.is_hidden:
            raise ValueError("A sample test case cannot be hidden")
        if not self.is_sample and not self.is_hidden:
            raise ValueError("Non-sample test cases must be hidden")
        return self


class TestCaseReplace(BaseModel):
    test_cases: list[TestCaseInput] = Field(min_length=1, max_length=100)

    @model_validator(mode="after")
    def unique_positions(self):
        positions = [item.position for item in self.test_cases]
        if len(positions) != len(set(positions)):
            raise ValueError("Test-case positions must be unique")
        return self


class TestCaseAdminResponse(TestCaseInput):
    model_config = ConfigDict(from_attributes=True)
    id: int
    question_id: int


class PublicTestCaseResponse(BaseModel):
    id: int
    position: int
    input_data: str
    expected_output: str
