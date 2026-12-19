from pydantic import BaseModel, ConfigDict, Field

class Credentials(BaseModel):
    username: str = Field(min_length=3, max_length=32, pattern=r'^[A-Za-z0-9._-]+$')
    password: str = Field(min_length=10, max_length=128)\n    remember_me: bool = False

class AccountView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    username: str

class TokenView(BaseModel):
    access_token: str
    token_type: str = 'bearer'
    expires_in: int
