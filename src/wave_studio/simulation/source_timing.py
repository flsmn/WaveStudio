"""Run-owned source schedule/provenance and explicit detector-window semantics."""
from wave_studio.domain.project import SourceObject
from wave_sim2d.sources import GAUSSIAN_COMPONENTS,GAUSSIAN_SPECTRAL_CUTOFF


def source_timing(project,scene):
    result=[]
    objects=[o for o in project.objects if isinstance(o,SourceObject)]
    for obj,prepared in zip(objects,scene.sources):
        first=getattr(prepared,'first_delay',0.);last=getattr(prepared,'last_delay',0.)
        result.append({'source_id':obj.id,'name':obj.name,'profile':obj.profile,'amplitude_semantics':obj.amplitude_semantics,
                       'mode':obj.time.mode,'envelope':'hann' if obj.time.mode=='pulse' else 'constant',
                       'start_time':obj.time.start_time,'duration':obj.time.duration if obj.time.mode=='pulse' else None,
                       'first_support_delay':first,'last_support_delay':last,'first_activity':obj.time.start_time+first,
                       'last_activity':obj.time.start_time+last+obj.time.duration if obj.time.mode=='pulse' else None,
                       **({'waist_definition':'1/e carrier field radius','spatial_truncation_radius':4*obj.waist_radius,
                           'angular_components':GAUSSIAN_COMPONENTS,'angular_spectral_cutoff_q':GAUSSIAN_SPECTRAL_CUTOFF,
                           'pulse_angular_density':'fixed carrier angular spectrum, common retarded plane waveforms'} if obj.profile=='gaussian' else {})})
    return result


def measurement_definition(profile):
    return {'quantity':'mean_field_squared','normalization':'integral of bilinear cell field-square samples divided by elapsed window time',
            'window_reference':'detector activation in run time','activation_time':profile['activated'],
            'settling_time':profile['begin']-profile['activated'],'window_begin':profile['begin'],
            'window_end':profile['begin']+profile['duration'],'window_duration':profile['duration'],
            'elapsed':profile['elapsed'],'sample_interval':profile['sample_interval'],'sample_count':profile['sample_count'],
            'time_quadrature':'endpoint samples with fractional first/last interval overlap',
            'interpretation':'finite-window mean u^2; not pulse energy or automatic transmission'}
