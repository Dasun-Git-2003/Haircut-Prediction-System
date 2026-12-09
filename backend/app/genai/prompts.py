def build_hairstyle_prompt(hairstyle_name: str, hairstyle_description: str, hair_type: str = "", high_quality: bool = False) -> str:
    """Builds a prompt for 3-angle haircut reference card generation."""
    hair_type_context = f"natural {hair_type} hair texture" if hair_type and hair_type != "unknown" else "natural hair texture"
    
    prompt = (
        f"A 3-angle haircut reference sheet for '{hairstyle_name.upper()}'. "
        f"Description: {hairstyle_description}. Hair texture: {hair_type_context}. "
        f"Format: 3-panel professional barber haircut reference card. "
        f"Top panel: 'FRONT 3/4 VIEW' large bust. "
        f"Bottom left: 'BACK' view. "
        f"Bottom right: 'RIGHT SIDE' profile view. "
        f"Header: Bold blue uppercase title '{hairstyle_name.upper()}' and subtitle '3 ANGLE HAIRCUT REFERENCE'. "
        f"Style: Studio pure white background, minimalist faceless smooth white mannequin bust, "
        f"with hyper-detailed, photorealistic hair strands, sharp tapering, realistic volume and texture. "
        f"Clean barber studio infographic aesthetic."
    )
    return prompt

def build_tryon_composite_prompt(hairstyle_name: str, hairstyle_description: str, hair_type: str = "") -> str:
    """Prompt for direct user try-on image synthesis."""
    hair_type_ctx = f" with {hair_type} hair texture" if hair_type and hair_type != "unknown" else ""
    return (
        f"Change only the hairstyle of the person in the input image to a {hairstyle_name} "
        f"({hairstyle_description}{hair_type_ctx}). "
        f"Preserve the exact identity and facial structure. "
        f"Preserve the eyes, eyebrows, nose, lips, ears, skin tone, facial expression, clothing, pose, lighting and background. "
        f"Modify only the hair region. "
        f"Create realistic individual hair strands, natural hairline, realistic volume, shadows and texture. "
        f"The result must look like a real professional haircut."
    )

